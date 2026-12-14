"""
Amphibia database models.

Defines species, scientific contributions, individual revisions
and independent scientific reviews.

Database relationships and constraints help maintain data
integrity, attribution and historical accountability.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from .validators import (
    validate_source_url,
    validate_extra_sources,
)


class Species(models.Model):
    """
    Represents a frog species documented within Amphibia.

    Registered contributors can create species articles through
    the application service layer.
    """

    # Store the commonly recognised name of the species.
    common_name = models.CharField(
        max_length=150,
    )

    # Store the scientific name of the species.
    scientific_name = models.CharField(
        max_length=150,
        unique=True,
    )

    # Provide a unique, readable article URL.
    slug = models.SlugField(
        max_length=180,
        unique=True,
    )

    # Store the scientific family.
    family = models.CharField(
        max_length=100,
    )

    # Store the scientific genus.
    genus = models.CharField(
        max_length=100,
    )

    # Record the original creator of the species article.
    # Nullable for compatibility with existing species records.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_species",
        null=True,
        blank=True,
        editable=False,
    )

    # Automatically record when the article was created.
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        # Use consistent ordering for search and pagination.
        ordering = ["common_name", "pk"]

        verbose_name_plural = "Species"

        constraints = [
            # Prevent duplicate scientific names regardless of case.
            models.UniqueConstraint(
                Lower("scientific_name"),
                name="unique_species_scientific_name_ci",
            ),

            # Prevent empty classification fields.
            models.CheckConstraint(
                condition=(
                    ~Q(common_name="")
                    & ~Q(scientific_name="")
                    & ~Q(family="")
                    & ~Q(genus="")
                    & ~Q(slug="")
                ),
                name="species_requires_classification",
            ),
        ]

    def clean(self):
        """Validate required species information."""

        super().clean()

        errors = {}

        required_fields = (
            "common_name",
            "scientific_name",
            "family",
            "genus",
            "slug",
        )

        # Reject missing or whitespace-only classification values.
        for field in required_fields:

            value = getattr(self, field, None)

            if not isinstance(value, str) or not value.strip():
                errors[field] = "This field cannot be empty."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        """Return a readable species representation."""

        return (
            f"{self.common_name} "
            f"({self.scientific_name})"
        )


class Category(models.TextChoices):
    """
    Defines the permitted scientific contribution categories.
    """

    TAXONOMY = "taxonomy", "Taxonomy"
    APPEARANCE = "appearance", "Appearance"
    HABITAT = "habitat", "Habitat"
    DISTRIBUTION = "distribution", "Distribution"
    BEHAVIOUR = "behaviour", "Behaviour"
    DIET = "diet", "Diet"
    REPRODUCTION = "reproduction", "Reproduction"
    CONSERVATION = "conservation", "Conservation"
    OTHER = "other", "Other"


class Contribution(models.Model):
    """
    Represents the permanent identity of a scientific contribution.

    The original contributor is preserved while individual edits
    are recorded as separate revisions.
    """

    # Associate the contribution with a species article.
    species = models.ForeignKey(
        Species,
        on_delete=models.PROTECT,
        related_name="contributions",
    )

    # Preserve the identity of the original contributor.
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="contributions",
    )

    # Identify the initial contribution supporting the species
    # article's taxonomic classification.
    is_initial_taxonomy = models.BooleanField(
        default=False,
        editable=False,
    )

    # Record the original publication date.
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [
            # Each species can have at most one designated
            # initial taxonomy contribution.
            models.UniqueConstraint(
                fields=["species"],
                condition=Q(is_initial_taxonomy=True),
                name="unique_initial_species_taxonomy",
            ),
        ]

    def __str__(self):
        """Return a readable contribution representation."""

        return (
            f"Contribution {self.pk}: "
            f"{self.species}"
        )


class Revision(models.Model):
    """
    Stores a specific version of a scientific contribution.

    Individual revisions preserve factual content, supporting
    references and the identity of the contributor responsible
    for that version.
    """

    # Associate the revision with its permanent contribution.
    contribution = models.ForeignKey(
        Contribution,
        on_delete=models.PROTECT,
        related_name="revisions",
    )

    # Record the contributor responsible for this revision.
    # Nullable temporarily to support existing revision records.
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_revisions",
        null=True,
        blank=True,
        editable=False,
    )

    # Store the sequential revision number.
    number = models.PositiveIntegerField()

    # Restrict the contribution to recognised categories.
    category = models.CharField(
        max_length=30,
        choices=Category.choices,
    )

    # Store the scientific statement.
    text = models.TextField(
        max_length=5000,
    )

    # Require a title identifying the primary reference.
    source_title = models.CharField(
        max_length=300,
    )

    # Require at least one supporting reference.
    source_url = models.URLField(
        max_length=2048,
        validators=[
            validate_source_url,
        ],
    )

    # Store optional additional references.
    extra_sources = models.JSONField(
        default=list,
        blank=True,
        validators=[
            validate_extra_sources,
        ],
    )

    # Automatically record the publication time of this revision.
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        # Display the most recent revisions first.
        ordering = ["-number"]

        permissions = [
            (
                "verify_revision",
                "Can verify scientific contributions",
            ),
        ]

        constraints = [
            # Prevent duplicate revision numbers within
            # the same scientific contribution.
            models.UniqueConstraint(
                fields=[
                    "contribution",
                    "number",
                ],
                name="unique_contribution_revision",
            ),

            # Revision numbering must begin at one.
            models.CheckConstraint(
                condition=Q(number__gte=1),
                name="positive_revision_number",
            ),

            # Prevent publication of empty contributions
            # or contributions without a primary reference.
            models.CheckConstraint(
                condition=(
                    ~Q(source_url="")
                    & ~Q(source_title="")
                    & ~Q(text="")
                ),
                name="revision_requires_content_and_source",
            ),

            # Enforce permitted scientific categories
            # at the database level.
            models.CheckConstraint(
                condition=Q(
                    category__in=Category.values
                ),
                name="valid_revision_category",
            ),
        ]

    @property
    def effective_author(self):
        """
        Return the contributor responsible for this revision.

        Older revisions use the original contributor because
        the previous application only permitted author editing.
        """

        if self.author_id is not None:
            return self.author

        return self.contribution.author

    @property
    def effective_author_id(self):
        """
        Return the responsible contributor's account identifier.
        """

        if self.author_id is not None:
            return self.author_id

        return self.contribution.author_id

    @property
    def status(self):
        """
        Determine the verification status of this revision.

        New revisions remain unreviewed until an authorised
        reviewer records a decision.
        """

        review = getattr(
            self,
            "review",
            None,
        )

        if review is None:
            return "unreviewed"

        return review.decision

    @property
    def is_verified(self):
        """
        Determine whether this specific revision is verified.
        """

        return self.status == ReviewDecision.VERIFIED

    def clean(self):
        """Validate scientific content and reference requirements."""

        super().clean()

        errors = {}

        required_fields = (
            "text",
            "source_title",
            "source_url",
        )

        # Reject empty and whitespace-only values.
        for field in required_fields:

            value = getattr(self, field, None)

            if not isinstance(value, str) or not value.strip():

                errors[field] = (
                    "This field cannot be empty."
                )

        # Ensure an initial taxonomy contribution remains
        # within the taxonomy category.
        if self.contribution_id is not None:

            try:
                contribution = self.contribution

            except Contribution.DoesNotExist:
                contribution = None

            if (
                contribution is not None
                and contribution.is_initial_taxonomy
                and self.category != Category.TAXONOMY
            ):

                errors["category"] = (
                    "The initial taxonomy contribution "
                    "must remain in the taxonomy category."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        """Return a readable revision representation."""

        return (
            f"Contribution {self.contribution_id}, "
            f"revision {self.number}"
        )


class ReviewDecision(models.TextChoices):
    """
    Defines the permitted scientific review decisions.
    """

    VERIFIED = "verified", "Verified"
    DISPUTED = "disputed", "Disputed"
    REJECTED = "rejected", "Rejected"


class Review(models.Model):
    """
    Stores an independent review of a particular revision.

    Verification applies exclusively to the revision that
    was examined by the authorised reviewer.
    """

    # Each revision can receive at most one review.
    revision = models.OneToOneField(
        Revision,
        on_delete=models.PROTECT,
        related_name="review",
    )

    # Preserve the identity of the reviewer.
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="scientific_reviews",
    )

    # Restrict decisions to recognised review statuses.
    decision = models.CharField(
        max_length=20,
        choices=ReviewDecision.choices,
    )

    # Require an explanation supporting the review decision.
    notes = models.TextField(
        max_length=2000,
    )

    # Record when the review was completed.
    reviewed_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-reviewed_at", "-pk"]

        constraints = [
            # Reject unrecognised verification decisions
            # at the database level.
            models.CheckConstraint(
                condition=Q(
                    decision__in=ReviewDecision.values
                ),
                name="valid_scientific_review_decision",
            ),

            # Require review notes.
            models.CheckConstraint(
                condition=~Q(notes=""),
                name="review_requires_notes",
            ),
        ]

    def clean(self):
        """
        Validate reviewer independence and review justification.

        Reviewer authorisation is separately enforced by
        the application permission and service layers.
        """

        super().clean()

        errors = {}

        # Ensure the reviewer and revision have been assigned.
        if (
            self.reviewer_id is not None
            and self.revision_id is not None
        ):

            try:
                revision = self.revision

                # Prevent both the original contributor and
                # the current revision author from reviewing it.
                restricted_reviewers = {
                    revision.contribution.author_id,
                    revision.effective_author_id,
                }

            except (
                Revision.DoesNotExist,
                Contribution.DoesNotExist,
            ):
                restricted_reviewers = set()

            if self.reviewer_id in restricted_reviewers:

                errors["reviewer"] = (
                    "Reviewers cannot review their own work."
                )

        # Require a non-empty explanation.
        if (
            not isinstance(self.notes, str)
            or not self.notes.strip()
        ):

            errors["notes"] = (
                "Review notes are required."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        """Return a readable review representation."""

        return (
            f"{self.revision}: "
            f"{self.decision}"
        )