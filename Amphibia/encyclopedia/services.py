"""
Amphibia business logic.

Handles community species publication, scientific contributions,
collaborative editing and independent scientific reviews.

Transactions, server-side validation and permission checks
help maintain database integrity and historical accountability.
"""

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import transaction
from django.utils.text import slugify

from .models import (
    Species,
    Category,
    Contribution,
    Revision,
    Review,
    ReviewDecision,
)

from .permissions import (
    can_contribute,
    can_edit,
    can_review_revision,
    can_view_rejected_revision,
)

from .validators import (
    validate_source_url,
    validate_extra_sources,
)


def _require_authenticated_user(user):
    """
    Ensure the requesting user is authenticated and active.
    """

    if not can_contribute(user):
        raise PermissionDenied(
            "An active contributor account is required."
        )


def _validate_text(value, field_name, max_length):
    """
    Validate required text independently of website forms.
    """

    # Reject values that are not strings.
    if not isinstance(value, str):
        raise ValidationError(
            f"{field_name} must contain text."
        )

    # Remove unnecessary surrounding whitespace.
    value = value.strip()

    # Reject empty and whitespace-only submissions.
    if not value:
        raise ValidationError(
            f"{field_name} is required."
        )

    # Enforce the maximum permitted length.
    if len(value) > max_length:
        raise ValidationError(
            f"{field_name} must not exceed "
            f"{max_length} characters."
        )

    return value


def _validate_contribution_data(data):
    """
    Validate scientific content and supporting references.

    Only explicitly permitted attributes are returned.
    Author identity, verification status and protected database
    attributes cannot be assigned through submitted data.
    """

    category = data.get("category")

    # Restrict contributions to recognised scientific categories.
    if category not in Category.values:
        raise ValidationError(
            "Invalid contribution category."
        )

    text = _validate_text(
        data.get("text"),
        "Scientific contribution",
        5000,
    )

    source_title = _validate_text(
        data.get("source_title"),
        "Primary source title",
        300,
    )

    source_url = _validate_text(
        data.get("source_url"),
        "Primary source URL",
        2048,
    )

    # Reject unsupported URL schemes and embedded credentials.
    validate_source_url(source_url)

    # Retrieve and validate additional references.
    extra_sources = data.get("extra_sources", [])

    validate_extra_sources(extra_sources)

    # Remove duplicate references while preserving their order.
    extra_sources = list(
        dict.fromkeys(extra_sources)
    )

    # Remove references that duplicate the primary source.
    extra_sources = [
        source
        for source in extra_sources
        if source != source_url
    ]

    return {
        "category": category,
        "text": text,
        "source_title": source_title,
        "source_url": source_url,
        "extra_sources": extra_sources,
    }


def _validate_species_data(data):
    """
    Validate and normalise species classification information.

    Formatting validation does not establish scientific accuracy.
    """

    # Validate the common species name.
    common_name = _validate_text(
        data.get("common_name"),
        "Common name",
        150,
    )

    common_name = " ".join(
        common_name.split()
    )

    # Validate the scientific species name.
    scientific_name = _validate_text(
        data.get("scientific_name"),
        "Scientific name",
        150,
    )

    parts = scientific_name.split()

    # Require a two-part scientific species name.
    if len(parts) != 2:
        raise ValidationError(
            "A two-part scientific species name is required."
        )

    # Restrict names to ASCII alphabetic characters.
    if not all(
        part.isascii() and part.isalpha()
        for part in parts
    ):
        raise ValidationError(
            "Scientific names must contain Latin letters only."
        )

    # Apply conventional scientific name capitalisation.
    scientific_name = (
        f"{parts[0].capitalize()} "
        f"{parts[1].lower()}"
    )

    # Validate the scientific genus.
    genus = _validate_text(
        data.get("genus"),
        "Genus",
        100,
    )

    if not genus.isascii() or not genus.isalpha():
        raise ValidationError(
            "Enter a valid scientific genus name."
        )

    genus = genus.capitalize()

    # Ensure the genus matches the scientific name.
    if genus.casefold() != parts[0].casefold():
        raise ValidationError(
            "The genus must match the scientific name."
        )

    # Validate the scientific family.
    family = _validate_text(
        data.get("family"),
        "Scientific family",
        100,
    )

    if not family.isascii() or not family.isalpha():
        raise ValidationError(
            "Enter a valid scientific family name."
        )

    family = family.capitalize()

    # Generate the article URL on the server.
    slug = slugify(scientific_name)

    if not slug:
        raise ValidationError(
            "A valid article URL could not be generated."
        )

    return {
        "common_name": common_name,
        "scientific_name": scientific_name,
        "family": family,
        "genus": genus,
        "slug": slug,
    }


def _create_revision(
    *,
    user,
    contribution,
    number,
    data,
):
    """
    Create a scientific revision with individual authorship.

    Existing revisions and scientific reviews are never
    overwritten by this operation.
    """

    _require_authenticated_user(user)

    # Validate scientific information independently of forms.
    validated_data = _validate_contribution_data(data)

    # Prevent the initial taxonomy contribution from being
    # reassigned to an unrelated scientific category.
    if (
        contribution.is_initial_taxonomy
        and validated_data["category"] != Category.TAXONOMY
    ):
        raise ValidationError(
            "The initial taxonomy contribution must "
            "remain in the taxonomy category."
        )

    # Record the actual author of this individual revision.
    revision = Revision(
        contribution=contribution,
        author=user,
        number=number,
        category=validated_data["category"],
        text=validated_data["text"],
        source_title=validated_data["source_title"],
        source_url=validated_data["source_url"],
        extra_sources=validated_data["extra_sources"],
    )

    # Validate model fields and database constraints.
    revision.full_clean()

    # Insert a new revision rather than modifying an old one.
    revision.save(force_insert=True)

    return revision


def _create_contribution(
    *,
    user,
    species,
    data,
    is_initial_taxonomy=False,
):
    """
    Create a contribution and its first scientific revision.

    This internal helper must be called within a transaction.
    """

    _require_authenticated_user(user)

    # Preserve the identity of the original contributor.
    contribution = Contribution(
        species=species,
        author=user,
        is_initial_taxonomy=is_initial_taxonomy,
    )

    # Validate relationships and contribution constraints.
    contribution.full_clean()

    contribution.save(force_insert=True)

    # Every new contribution begins at revision number one.
    return _create_revision(
        user=user,
        contribution=contribution,
        number=1,
        data=data,
    )


def _get_current_revision(contribution):
    """
    Retrieve the most recent revision of a contribution.
    """

    revision = (
        contribution.revisions
        .select_related(
            "author",
            "contribution__author",
            "review",
        )
        .order_by("-number")
        .first()
    )

    # Handle incomplete contribution records safely.
    if revision is None:
        raise ValidationError(
            "This contribution has no available revisions."
        )

    return revision


@transaction.atomic
def publish_species(*, user, data):
    """
    Allow any active registered user to create a species article.

    No administrator privileges or prior scientific approval
    are required.

    The species and its initial sourced contribution are
    created within the same database transaction.
    """

    _require_authenticated_user(user)

    # Validate the submitted scientific classification.
    species_data = _validate_species_data(data)

    # Validate the description and its mandatory references.
    # The initial category is assigned by the server.
    contribution_data = _validate_contribution_data(
        {
            "category": Category.TAXONOMY,
            "text": data.get("text"),
            "source_title": data.get("source_title"),
            "source_url": data.get("source_url"),
            "extra_sources": data.get("extra_sources", []),
        }
    )

    # Prevent duplicate scientific species names.
    if Species.objects.filter(
        scientific_name__iexact=species_data["scientific_name"]
    ).exists():

        raise ValidationError(
            "This species already exists. "
            "Please contribute to its existing article."
        )

    # Prevent conflicting article URLs.
    if Species.objects.filter(
        slug=species_data["slug"]
    ).exists():

        raise ValidationError(
            "An article with this URL already exists."
        )

    # Store the original classification within the sourced revision.
    description = (
        f"Common name: {species_data['common_name']}\n"
        f"Scientific name: {species_data['scientific_name']}\n"
        f"Family: {species_data['family']}\n"
        f"Genus: {species_data['genus']}\n\n"
        f"{contribution_data['text']}"
    )

    # Ensure classification and description fit the model limit.
    description = _validate_text(
        description,
        "Species description and classification",
        5000,
    )

    # Record the authenticated creator of the species article.
    species = Species(
        common_name=species_data["common_name"],
        scientific_name=species_data["scientific_name"],
        family=species_data["family"],
        genus=species_data["genus"],
        slug=species_data["slug"],
        created_by=user,
    )

    # Validate species fields and uniqueness constraints.
    species.full_clean()

    # Insert the species directory record.
    species.save(force_insert=True)

    # Create the initial sourced taxonomy contribution.
    _create_contribution(
        user=user,
        species=species,
        is_initial_taxonomy=True,
        data={
            "category": Category.TAXONOMY,
            "text": description,
            "source_title": contribution_data["source_title"],
            "source_url": contribution_data["source_url"],
            "extra_sources": contribution_data["extra_sources"],
        },
    )

    # No review is created automatically.
    return species


@transaction.atomic
def publish_contribution(*, user, species, data):
    """
    Allow any active registered contributor to publish
    scientific information under an existing species article.
    """

    _require_authenticated_user(user)

    # Ordinary contributions cannot designate themselves
    # as the species article's initial taxonomy contribution.
    return _create_contribution(
        user=user,
        species=species,
        data=data,
        is_initial_taxonomy=False,
    )


@transaction.atomic
def revise_contribution(
    *,
    user,
    contribution,
    expected_number,
    data,
):
    """
    Create a new version of an existing scientific contribution.

    Collaborative editing allows different contributors to
    improve existing information while preserving every
    historical revision and review record.
    """

    _require_authenticated_user(user)

    # Lock the contribution to coordinate concurrent edits.
    contribution = (
        Contribution.objects
        .select_for_update()
        .get(pk=contribution.pk)
    )

    # Enforce the configured editing permission policy.
    if not can_edit(user, contribution):
        raise PermissionDenied(
            "You do not have permission to edit this contribution."
        )

    # Retrieve the latest stored revision after locking.
    current_revision = _get_current_revision(
        contribution
    )

    # Recheck rejected-content access inside the transaction.
    # This prevents general editing permissions from granting
    # unrestricted access to rejected scientific information.
    if (
        current_revision.status == ReviewDecision.REJECTED
        and not can_view_rejected_revision(
            user,
            current_revision,
        )
    ):
        raise PermissionDenied(
            "You do not have permission to edit this rejected revision."
        )

    # Reject invalid revision identifiers.
    if (
        type(expected_number) is not int
        or expected_number < 1
    ):
        raise ValidationError(
            "Invalid revision number."
        )

    # Prevent outdated forms from creating conflicting revisions.
    if current_revision.number != expected_number:
        raise ValidationError(
            "This contribution has changed. "
            "Reload the page before editing."
        )

    # Validate the proposed scientific content.
    validated_data = _validate_contribution_data(data)

    # Prevent unnecessary revisions containing identical information.
    if (
        current_revision.category == validated_data["category"]
        and current_revision.text == validated_data["text"]
        and current_revision.source_title == validated_data["source_title"]
        and current_revision.source_url == validated_data["source_url"]
        and current_revision.extra_sources == validated_data["extra_sources"]
    ):
        raise ValidationError(
            "No changes were detected in this contribution."
        )

    # Create the next revision using the actual editing account.
    # Previous verification does not transfer to this revision.
    return _create_revision(
        user=user,
        contribution=contribution,
        number=current_revision.number + 1,
        data=validated_data,
    )


@transaction.atomic
def review_contribution(
    *,
    user,
    revision,
    decision,
    notes,
):
    """
    Record an independent review of a scientific revision.

    Only authorised reviewers may assess scientific content.
    The original contributor and individual revision author
    cannot review that revision.
    """

    _require_authenticated_user(user)

    # Lock the permanent contribution to coordinate
    # simultaneous edits and reviews.
    contribution = (
        Contribution.objects
        .select_for_update()
        .get(pk=revision.contribution_id)
    )

    # Retrieve the latest revision after acquiring the lock.
    current_revision = _get_current_revision(
        contribution
    )

    # Check reviewer authorisation and independence.
    # This checks both the original contributor and revision author.
    if not can_review_revision(
        user,
        current_revision,
    ):
        raise PermissionDenied(
            "You are not authorised to review this revision."
        )

    # Prevent reviewers from assessing outdated revisions.
    if current_revision.pk != revision.pk:
        raise ValidationError(
            "This revision is no longer current."
        )

    # Prevent duplicate or overwritten review decisions.
    if Review.objects.filter(
        revision=current_revision
    ).exists():

        raise ValidationError(
            "This revision has already been reviewed."
        )

    # Restrict review decisions to recognised statuses.
    if decision not in ReviewDecision.values:
        raise ValidationError(
            "Invalid scientific review decision."
        )

    # Require an explanation of the scientific assessment.
    notes = _validate_text(
        notes,
        "Review justification",
        2000,
    )

    # Assign reviewer identity from the authenticated account.
    review = Review(
        revision=current_revision,
        reviewer=user,
        decision=decision,
        notes=notes,
    )

    # Validate reviewer independence and model constraints.
    review.full_clean()

    # Insert a new review without overwriting previous records.
    review.save(force_insert=True)

    return review