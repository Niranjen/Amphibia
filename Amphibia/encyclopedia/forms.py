"""
Amphibia form definitions.

Responsible for validating information submitted through
registration, species creation, scientific contributions,
contribution editing and scientific reviews.
"""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Category, ReviewDecision

from .validators import (
    validate_source_url,
    validate_extra_sources,
)


# Retrieve Django's configured authentication model.
User = get_user_model()


class RegistrationForm(UserCreationForm):
    """
    Register ordinary contributor accounts.

    Django handles password validation and password hashing.
    Users cannot assign administrative or reviewer permissions
    through this form.
    """

    class Meta:
        model = User

        # Only allow the username and inherited password fields.
        fields = ("username",)


class ContributionForm(forms.Form):
    """
    Validate a scientific contribution before publication.

    Database operations are delegated to the service layer.
    """

    # Restrict categories to the predefined model choices.
    category = forms.ChoiceField(
        choices=Category.choices,
        label="Contribution category",
    )

    # Collect the scientific statement and limit its length.
    text = forms.CharField(
        required=True,
        max_length=5000,
        strip=True,
        label="Scientific contribution",
        widget=forms.Textarea(
            attrs={
                "rows": 7,
                "placeholder": (
                    "Enter a factual statement supported "
                    "by scientific evidence."
                ),
            }
        ),
    )

    # Every primary reference must have a title.
    source_title = forms.CharField(
        required=True,
        max_length=300,
        strip=True,
        label="Primary source title",
    )

    # Require at least one valid supporting reference.
    source_url = forms.URLField(
        required=True,
        max_length=2048,
        assume_scheme="https",
        validators=[validate_source_url],
        label="Primary source URL",
    )

    # Allow contributors to provide additional references.
    extra_sources = forms.CharField(
        required=False,
        max_length=22000,
        strip=True,
        label="Additional references",
        help_text="Enter one complete HTTP or HTTPS URL per line.",
        widget=forms.Textarea(
            attrs={
                "rows": 4,
            }
        ),
    )

    def clean_extra_sources(self):
        """
        Convert additional reference URLs into a validated list.
        """

        raw_sources = self.cleaned_data["extra_sources"]

        # Separate URLs and remove empty lines.
        sources = [
            line.strip()
            for line in raw_sources.splitlines()
            if line.strip()
        ]

        # Remove duplicate URLs while preserving their order.
        sources = list(dict.fromkeys(sources))

        # Validate every URL and enforce the reference limit.
        validate_extra_sources(sources)

        return sources

    def clean(self):
        """
        Prevent the primary reference from being duplicated
        in the additional reference list.
        """

        cleaned_data = super().clean()

        primary_source = cleaned_data.get("source_url")

        extra_sources = cleaned_data.get("extra_sources")

        if primary_source and extra_sources is not None:

            cleaned_data["extra_sources"] = [
                source
                for source in extra_sources
                if source != primary_source
            ]

        return cleaned_data


class EditContributionForm(ContributionForm):
    """
    Extend the contribution form with revision tracking.

    The revision number detects outdated editing forms.
    Authorisation must still be enforced by the service layer.
    """

    expected_number = forms.IntegerField(
        required=True,
        min_value=1,
        widget=forms.HiddenInput(),
    )


class ReviewForm(forms.Form):
    """
    Collect an authorised reviewer's scientific assessment.

    Reviewer identity and permissions are determined on the
    server rather than through submitted form fields.
    """

    # Restrict decisions to recognised verification statuses.
    decision = forms.ChoiceField(
        required=True,
        choices=ReviewDecision.choices,
        label="Review decision",
    )

    # Require reviewers to explain their assessment.
    notes = forms.CharField(
        required=True,
        max_length=2000,
        strip=True,
        label="Review justification",
        widget=forms.Textarea(
            attrs={
                "rows": 5,
                "placeholder": (
                    "Explain whether the references support "
                    "the scientific contribution."
                ),
            }
        ),
    )


class SpeciesSubmissionForm(ContributionForm):
    """
    Allow contributors to submit a new frog species article.

    Inherits mandatory reference validation from ContributionForm.
    Species creation does not require administrator privileges.
    """

    # Collect the commonly recognised species name.
    common_name = forms.CharField(
        required=True,
        max_length=150,
        strip=True,
        label="Common name",
    )

    # Collect the scientific binomial name.
    scientific_name = forms.CharField(
        required=True,
        max_length=150,
        strip=True,
        label="Scientific name",
        help_text="For example, Agalychnis callidryas.",
    )

    # Collect the taxonomic family.
    family = forms.CharField(
        required=True,
        max_length=100,
        strip=True,
        label="Scientific family",
    )

    # Collect the taxonomic genus.
    genus = forms.CharField(
        required=True,
        max_length=100,
        strip=True,
        label="Genus",
    )

    # The initial species contribution must concern taxonomy.
    category = forms.ChoiceField(
        required=True,
        choices=[
            (Category.TAXONOMY, "Taxonomy"),
        ],
        initial=Category.TAXONOMY,
        widget=forms.HiddenInput(),
    )

    # Collect the initial description of the species.
    text = forms.CharField(
        required=True,
        max_length=5000,
        strip=True,
        label="Species description",
        help_text=(
            "Describe the species and provide evidence supporting "
            "its identification and scientific classification."
        ),
        widget=forms.Textarea(
            attrs={
                "rows": 8,
                "placeholder": (
                    "Enter the species description using "
                    "reliable scientific references."
                ),
            }
        ),
    )

    # Define the order in which fields appear on the website.
    field_order = [
        "common_name",
        "scientific_name",
        "family",
        "genus",
        "category",
        "text",
        "source_title",
        "source_url",
        "extra_sources",
    ]

    def clean_common_name(self):
        """Normalise unnecessary whitespace in the common name."""

        name = self.cleaned_data["common_name"]

        return " ".join(name.split())

    def clean_scientific_name(self):
        """
        Validate and normalise the scientific species name.
        """

        name = self.cleaned_data["scientific_name"]

        # Remove unnecessary whitespace.
        parts = name.split()

        # A binomial species name must contain two components.
        if len(parts) != 2:

            raise forms.ValidationError(
                "Enter a two-part scientific species name."
            )

        genus, species = parts

        # Restrict this implementation to Latin-letter names.
        if not all(
            part.isascii() and part.isalpha()
            for part in parts
        ):

            raise forms.ValidationError(
                "The scientific name must contain Latin letters only."
            )

        # Apply conventional scientific name capitalisation.
        return f"{genus.capitalize()} {species.lower()}"

    def clean_family(self):
        """Validate and normalise the scientific family name."""

        family = self.cleaned_data["family"]

        if not family.isascii() or not family.isalpha():

            raise forms.ValidationError(
                "Enter a valid scientific family name."
            )

        return family.capitalize()

    def clean_genus(self):
        """Validate and normalise the scientific genus name."""

        genus = self.cleaned_data["genus"]

        if not genus.isascii() or not genus.isalpha():

            raise forms.ValidationError(
                "Enter a valid scientific genus name."
            )

        return genus.capitalize()

    def clean(self):
        """
        Validate relationships between the submitted species fields.
        """

        # Retain the parent form's reference validation.
        cleaned_data = super().clean()

        scientific_name = cleaned_data.get("scientific_name")
        genus = cleaned_data.get("genus")
        family = cleaned_data.get("family")
        common_name = cleaned_data.get("common_name")
        description = cleaned_data.get("text")

        # Ensure the genus matches the first part of the
        # scientific species name.
        if scientific_name and genus:

            scientific_genus = scientific_name.split()[0]

            if scientific_genus.casefold() != genus.casefold():

                self.add_error(
                    "genus",
                    "The genus must match the scientific name.",
                )

        # The publication service combines classification details
        # and the description into one stored revision.
        # Ensure the complete revision fits the model's limit.
        if all([
            common_name,
            scientific_name,
            family,
            genus,
            description,
        ]):

            combined_text = (
                f"Common name: {common_name}\n"
                f"Scientific name: {scientific_name}\n"
                f"Family: {family}\n"
                f"Genus: {genus}\n\n"
                f"{description}"
            )

            if len(combined_text) > 5000:

                self.add_error(
                    "text",
                    "The description and classification details "
                    "must not exceed 5,000 characters in total.",
                )

        return cleaned_data