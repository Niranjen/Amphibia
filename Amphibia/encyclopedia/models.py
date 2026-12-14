from django.db import models

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from .validators import (
    validate_source_url,
    validate_extra_sources,
)


class Species(models.Model):
    """Stores the taxonomic information of a frog species."""

    common_name = models.CharField(max_length=150)

    scientific_name = models.CharField(
        max_length=150,
        unique=True,
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
    )

    family = models.CharField(max_length=100)

    genus = models.CharField(max_length=100)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["common_name"]
        verbose_name_plural = "Species"

    def __str__(self):
        return f"{self.common_name} ({self.scientific_name})"


class Category(models.TextChoices):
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
    Represents the permanent identity of a factual contribution.

    The actual factual content is stored in Revision.
    """

    species = models.ForeignKey(
        Species,
        on_delete=models.PROTECT,
        related_name="contributions",
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="contributions",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Contribution {self.pk}: {self.species}"


class Revision(models.Model):
    """
    Stores a particular version of a factual contribution.

    Each revision must have at least one source.
    """

    contribution = models.ForeignKey(
        Contribution,
        on_delete=models.PROTECT,
        related_name="revisions",
    )

    number = models.PositiveIntegerField()

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
    )

    text = models.TextField(max_length=5000)

    source_title = models.CharField(max_length=300)

    source_url = models.URLField(
        max_length=2048,
        validators=[validate_source_url],
    )

    extra_sources = models.JSONField(
        default=list,
        blank=True,
        validators=[validate_extra_sources],
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]

        permissions = [
            (
                "verify_revision",
                "Can verify scientific contributions",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["contribution", "number"],
                name="unique_contribution_revision",
            ),
            models.CheckConstraint(
                condition=Q(number__gte=1),
                name="positive_revision_number",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(source_url="")
                    & ~Q(source_title="")
                    & ~Q(text="")
                ),
                name="revision_requires_content_and_source",
            ),
        ]

    @property
    def status(self):
        """
        A revision is unreviewed until a review exists.
        """

        review = getattr(self, "review", None)

        if review is None:
            return "unreviewed"

        return review.decision

    def clean(self):
        super().clean()

        for field in ("text", "source_title", "source_url"):
            value = getattr(self, field, "")

            if not value or not value.strip():
                raise ValidationError({
                    field: "This field cannot be empty."
                })

    def __str__(self):
        return (
            f"Contribution {self.contribution_id}, "
            f"revision {self.number}"
        )


class ReviewDecision(models.TextChoices):
    VERIFIED = "verified", "Verified"
    DISPUTED = "disputed", "Disputed"
    REJECTED = "rejected", "Rejected"


class Review(models.Model):
    """
    Stores an authorised review of a specific revision.

    A review applies only to the version that was examined.
    """

    revision = models.OneToOneField(
        Revision,
        on_delete=models.PROTECT,
        related_name="review",
    )

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="scientific_reviews",
    )

    decision = models.CharField(
        max_length=20,
        choices=ReviewDecision.choices,
    )

    notes = models.TextField(max_length=2000)

    reviewed_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()

        if self.reviewer_id == self.revision.contribution.author_id:
            raise ValidationError(
                "Reviewers cannot review their own contributions."
            )

        if not self.notes or not self.notes.strip():
            raise ValidationError(
                "Review notes are required."
            )

    def __str__(self):
        return f"{self.revision}: {self.decision}"
