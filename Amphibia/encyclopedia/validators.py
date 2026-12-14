from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator


def validate_source_url(value):
    """
    Accept only HTTP and HTTPS source URLs.

    This validates the URL format, not the scientific
    credibility or availability of the source.
    """

    validator = URLValidator(
        schemes=["http", "https"]
    )

    validator(value)

    parsed_url = urlsplit(value)

    # Prevent URLs containing embedded credentials.
    if parsed_url.username or parsed_url.password:
        raise ValidationError(
            "Source URLs must not contain credentials."
        )


def validate_extra_sources(value):
    """Validate a collection of additional source URLs."""

    if not isinstance(value, list):
        raise ValidationError(
            "Additional sources must be provided as a list."
        )

    if len(value) > 10:
        raise ValidationError(
            "A maximum of 10 additional sources is permitted."
        )

    for source in value:
        if not isinstance(source, str):
            raise ValidationError(
                "Each source must be a URL."
            )

        if len(source) > 2048:
            raise ValidationError(
                "Source URL is too long."
            )

        validate_source_url(source)