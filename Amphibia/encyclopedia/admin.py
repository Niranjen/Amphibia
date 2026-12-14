from django.contrib import admin

"""
Amphibia administration configuration.
"""

from django.contrib import admin

from .models import (
    Species,
    Contribution,
    Revision,
    Review,
)


@admin.register(Species)
class SpeciesAdmin(admin.ModelAdmin):
    """
    Manage the scientific species directory.
    """

    # Columns displayed in the species directory.
    list_display = (
        "common_name",
        "scientific_name",
        "family",
        "genus",
    )

    # Permit searches using scientific information.
    search_fields = (
        "common_name",
        "scientific_name",
        "family",
        "genus",
    )

    # Provide taxonomic filtering.
    list_filter = (
        "family",
        "genus",
    )

    # Generate the URL slug from the scientific name.
    prepopulated_fields = {
        "slug": ("scientific_name",),
    }

    list_per_page = 50

    def has_delete_permission(self, request, obj=None):
        """
        Prevent accidental deletion of species and their history.
        """

        return False


class ReadOnlyAdmin(admin.ModelAdmin):
    """
    Reusable read-only administrator configuration.

    Inheriting from this class disables direct creation,
    modification and deletion through Django Admin.
    """

    # Disable bulk administrative actions.
    actions = None

    list_per_page = 50

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False


@admin.register(Contribution)
class ContributionAdmin(ReadOnlyAdmin):
    """
    Inspect published contribution identities and authors.
    """

    list_display = (
        "id",
        "species",
        "author",
        "created_at",
    )

    search_fields = (
        "species__common_name",
        "species__scientific_name",
        "author__username",
    )

    # Reduce repeated related-record queries.
    list_select_related = (
        "species",
        "author",
    )


@admin.register(Revision)
class RevisionAdmin(ReadOnlyAdmin):
    """
    Inspect scientific content and revision history.
    """

    list_display = (
        "contribution",
        "number",
        "category",
        "created_at",
    )

    list_filter = (
        "category",
    )

    search_fields = (
        "text",
        "source_title",
    )

    list_select_related = (
        "contribution__species",
    )


@admin.register(Review)
class ReviewAdmin(ReadOnlyAdmin):
    """
    Inspect independent scientific verification records.
    """

    list_display = (
        "revision",
        "reviewer",
        "decision",
        "reviewed_at",
    )

    list_filter = (
        "decision",
    )

    list_select_related = (
        "revision",
        "reviewer",
    )


# Customise the administration interface branding.
admin.site.site_header = "Amphibia Administration"

admin.site.site_title = "Amphibia"

admin.site.index_title = "Encyclopedia Management"
