"""
Amphibia database selectors.

Contains read-only database queries used by website views.
"""

from django.db.models import (
    OuterRef,
    Q,
    Subquery,
)

from .models import (
    Species,
    Revision,
    ReviewDecision,
)


def search_species(query=""):
    """
    Search the species directory using taxonomic information.
    """

    # Begin with all available species.
    species = Species.objects.all()

    # Limit the search input to a reasonable size.
    query = query.strip()[:200]

    if query:

        # Django parameterises these query values.
        # Do not construct SQL statements using string concatenation.
        species = species.filter(

            Q(common_name__icontains=query)

            | Q(scientific_name__icontains=query)

            | Q(family__icontains=query)

            | Q(genus__icontains=query)
        )

    # Include a unique secondary sort for stable pagination.
    return species.order_by("common_name", "pk")


def current_revisions(species):
    """
    Retrieve the most recent revision of every contribution.

    Rejected contributions are excluded from species articles.
    """

    # Determine the latest revision number for each contribution.
    latest_revision = (
        Revision.objects
        .filter(
            contribution_id=OuterRef("contribution_id")
        )
        .order_by("-number")
        .values("number")[:1]
    )

    return (

        Revision.objects

        # Only retrieve revisions belonging to the requested species.
        .filter(
            contribution__species=species,
            number=Subquery(latest_revision),
        )

        # Rejected information must not appear as a current fact.
        .exclude(
            review__decision=ReviewDecision.REJECTED
        )

        # Retrieve related records in the same database query.
        # This reduces unnecessary repeated database operations.
        .select_related(
            "contribution",
            "contribution__author",
            "review",
            "review__reviewer",
        )

        # Return contributions in a consistent order.
        .order_by("category", "created_at", "pk")
    )


def contribution_history(contribution):
    """
    Retrieve historical revisions and their review records.

    The view and template determine which rejected information
    may be displayed to the requesting user.
    """

    return (

        contribution.revisions

        .select_related(
            "review",
            "review__reviewer",
        )

        .order_by("-number")
    )