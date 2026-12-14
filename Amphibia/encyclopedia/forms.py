"""
Amphibia form definitions.

Responsible for validating information submitted through
registration, contribution and scientific review forms.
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

    Django handles password validation and secure password hashing.
    Users cannot assign administrative or reviewer permissions
    through this form.
    """

    class Meta:

        model = User

        # Explicitly allow only the username.
        # Password fields are inherited from UserCreationForm.
        fields = ("username",)


class ContributionForm(forms.Form):
    """
    Validate a scientific contribution before publication.

    This form does not directly create or modify database records.
    Database operations are delegated to the service layer.
    """

    category = forms.ChoiceField(

        # Restrict categories to the predefined model choices.
        choices=Category.choices,

        label="Contribution category",
    )

    text = forms.CharField(

        # Prevent unnecessarily large submissions.
        max_length=5000,

        # Remove leading and trailing whitespace.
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

    source_title = forms.CharField(

        # Every primary source must have a title.
        required=True,

        max_length=300,

        strip=True,

        label="Primary source title",
    )

    source_url = forms.URLField(

        # At least one source is mandatory.
        required=True,

        max_length=2048,

        # Assume HTTPS when a scheme is not supplied.
        assume_scheme="https",

        # Reject unsupported URL schemes and embedded credentials.
        validators=[validate_source_url],

        label="Primary source URL",
    )

    extra_sources = forms.CharField(

        # Additional references are optional.
        required=False,

        max_length=22000,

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

        # Retrieve the value already validated by Django.
        raw_sources = self.cleaned_data["extra_sources"]

        # Separate URLs and remove empty lines.
        sources = [
            line.strip()
            for line in raw_sources.splitlines()
            if line.strip()
        ]

        # Remove duplicate references while preserving their order.
        sources = list(dict.fromkeys(sources))

        # Validate every reference and enforce the maximum count.
        validate_extra_sources(sources)

        return sources


class EditContributionForm(ContributionForm):
    """
    Extend the contribution form with revision tracking.

    The hidden revision number detects outdated editing forms.
    It is not trusted as proof of authorisation.
    """

    expected_number = forms.IntegerField(

        min_value=1,

        widget=forms.HiddenInput(),
    )


class ReviewForm(forms.Form):
    """
    Collect a trusted reviewer's scientific assessment.

    Reviewer identity and permissions are determined on the server,
    never through user-supplied form fields.
    """

    decision = forms.ChoiceField(

        # Prevent arbitrary verification statuses.
        choices=ReviewDecision.choices,

        label="Review decision",
    )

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