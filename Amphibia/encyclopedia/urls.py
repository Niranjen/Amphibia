"""
URL routes for the Amphibia encyclopedia.

Connects public articles, account registration, species creation,
scientific contributions, collaborative editing and scientific
reviews to their corresponding views.
"""

from django.urls import path

from . import views


# Prevent URL naming conflicts with other Django applications.
app_name = "encyclopedia"


urlpatterns = [
    # Display the public encyclopedia homepage.
    path(
        "",
        views.home,
        name="home",
    ),

    # Allow visitors to register contributor accounts.
    path(
        "register/",
        views.register,
        name="register",
    ),

    # Allow registered users to create new species articles.
    # This must appear before the dynamic species slug route.
    path(
        "species/new/",
        views.add_species,
        name="add_species",
    ),

    # Display an individual species article.
    path(
        "species/<slug:slug>/",
        views.species_detail,
        name="species",
    ),

    # Allow registered users to publish scientific contributions.
    path(
        "species/<slug:slug>/contribute/",
        views.add_contribution,
        name="contribute",
    ),

    # Create a new revision of an existing scientific contribution.
    # Editing permissions are enforced by the view and service layer.
    path(
        "contribution/<int:pk>/edit/",
        views.edit_contribution,
        name="edit",
    ),

    # Display historical revisions and scientific review records.
    path(
        "contribution/<int:pk>/history/",
        views.history,
        name="history",
    ),

    # Allow authorised reviewers to assess scientific contributions.
    # Reviewer permissions are enforced on the server.
    path(
        "revision/<int:pk>/review/",
        views.review_revision,
        name="review",
    ),
]