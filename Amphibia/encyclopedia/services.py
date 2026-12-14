"""
Amphibia business logic.

All scientific contribution and review operations should pass
through this service layer.

Transactions prevent partially completed database operations.
"""

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import transaction

from .models import (
    Contribution,
    Revision,
    Review,
)

from .permissions import (
    can_edit,
    can_review_contribution,
)

from .validators import validate_extra_sources


def _create_revision(contribution, number, data):
    """
    Internal helper for creating a scientific revision.

    Only explicitly permitted attributes are assigned.
    This prevents mass assignment of protected attributes.
    """

    # Validate additional sources even when this service is called
    # from somewhere other than a website form.
    extra_sources = data.get("extra_sources", [])

    validate_extra_sources(extra_sources)

    # Construct a new revision instead of modifying an old one.
    revision = Revision(
        contribution=contribution,
        number=number,
        category=data["category"],
        text=data["text"],
        source_title=data["source_title"],
        source_url=data["source_url"],
        extra_sources=extra_sources,
    )

    # Django does not automatically call full_clean() when saving.
    # Explicitly validate fields, model rules and constraints.
    revision.full_clean()

    # Insert a new database record.
    revision.save(force_insert=True)

    return revision


@transaction.atomic
def publish_contribution(*, user, species, data):
    """
    Publish a new scientific contribution.

    If revision validation fails, the transaction rolls back,
    preventing an empty contribution from being stored.
    """

    # Anonymous and disabled accounts cannot publish information.
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied

    # The author is assigned from the authenticated account.
    # Never accept author identity from submitted form data.
    contribution = Contribution.objects.create(
        species=species,
        author=user,
    )

    # All new contributions begin at revision number one.
    return _create_revision(
        contribution=contribution,
        number=1,
        data=data,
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
    Create a new version of an existing contribution.

    Previous factual statements and verification records
    are preserved for historical accountability.
    """

    # Lock the contribution during modification.
    # PostgreSQL provides row-level locking.
    contribution = (
        Contribution.objects
        .select_for_update()
        .get(pk=contribution.pk)
    )

    # Perform the permission check again inside the service.
    # Hiding an edit button is not sufficient security.
    if not can_edit(user, contribution):
        raise PermissionDenied

    # Retrieve the most recent stored revision.
    current_revision = contribution.revisions.latest("number")

    # Reject outdated editing forms.
    if current_revision.number != expected_number:

        raise ValidationError(
            "This contribution has changed. "
            "Reload the page before editing."
        )

    # Create a new revision rather than overwriting the old one.
    # A new revision does not inherit any previous verification.
    return _create_revision(
        contribution=contribution,
        number=current_revision.number + 1,
        data=data,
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
    Record an independent review of a scientific contribution.

    Each revision can receive one review in this implementation.
    """

    # Lock the contribution to coordinate edits and reviews.
    contribution = (
        Contribution.objects
        .select_for_update()
        .get(pk=revision.contribution_id)
    )

    # Confirm that the reviewer has the correct permission
    # and is not the original author.
    if not can_review_contribution(user, contribution):
        raise PermissionDenied

    # A reviewer may only review the latest revision.
    current_revision = contribution.revisions.latest("number")

    if current_revision.pk != revision.pk:

        raise ValidationError(
            "This revision is no longer current."
        )

    # Prevent duplicate or overwritten reviews.
    if Review.objects.filter(revision=current_revision).exists():

        raise ValidationError(
            "This revision has already been reviewed."
        )

    # Use the authenticated reviewer identity.
    review = Review(
        revision=current_revision,
        reviewer=user,
        decision=decision,
        notes=notes,
    )

    # Validate the decision, reviewer relationship and review notes.
    review.full_clean()

    # A review is inserted rather than updating an existing record.
    review.save(force_insert=True)

    return review