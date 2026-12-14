"""
Main URL configuration for Amphibia.
"""

from django.contrib import admin

from django.contrib.auth import views as auth_views

from django.urls import include, path


urlpatterns = [

    # Restricted Django administration interface.
    path(
        "admin/",
        admin.site.urls,
    ),

    # Use Django's established authentication implementation.
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(),
        name="login",
    ),

    # Django 5.2 requires POST for logout.
    path(
        "accounts/logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),

    # Include the encyclopedia application's URL routes.
    path(
        "",
        include("encyclopedia.urls"),
    ),
]