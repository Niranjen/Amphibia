"""
URL routes for the Amphibia encyclopedia.
"""

from django.urls import path

from . import views


# Namespace prevents URL name conflicts with other Django apps.
app_name = "encyclopedia"


urlpatterns = [

    # Public encyclopedia homepage.
    path(
        "",
        views.home,
        name="home",
    ),

    # Contributor account registration.
    path(
        "register/",
        views.register,
        name="register",
    ),

    # Public species article.
    path(
        "species/<slug:slug>/",
        views.species_detail,
        name="species",
    ),

    # Authenticated scientific contribution.
    path(
        "species/<slug:slug>/contribute/",
        views.add_contribution,
        name="contribute",
    ),

    # Author-only contribution modification.
    path(
        "contribution/<int:pk>/edit/",
        views.edit_contribution,
        name="edit",
    ),

    # Historical contribution revisions.
    path(
        "contribution/<int:pk>/history/",
        views.history,
        name="history",
    ),

    # Authorised scientific review.
    path(
        "revision/<int:pk>/review/",
        views.review_revision,
        name="review",
    ),
]