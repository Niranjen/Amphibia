"""
Amphibia permission policies.

Controls scientific publication, collaborative editing,
access to rejected contributions and independent verification.

Permissions must be enforced by both the view and service layers.
"""

from django.conf import settings


def can_contribute(user):
    """
    Allow any authenticated and active user to contribute
    scientific information or create species articles.
    """

    return (
        user.is_authenticated
        and user.is_active
    )


def can_edit(user, contribution):
    """
    Determine whether a user may edit a scientific contribution.

    Once collaborative editing is enabled, any active registered
    contributor may create a new revision of an existing fact.

    Existing revisions must never be overwritten.
    """

    if not can_contribute(user):
        return False

    # Keep collaborative editing disabled until revision
    # authorship is correctly recorded by the service layer.
    collaborative_editing = getattr(
        settings,
        "AMPHIBIA_COLLABORATIVE_EDITING",
        False,
    )

    if collaborative_editing:
        return True

    # Preserve the existing editing policy during migration.
    return user.pk == contribution.author_id


def can_review(user):
    """
    Determine whether a user is authorised to perform
    independent scientific reviews.
    """

    return (
        can_contribute(user)
        and user.has_perm(
            "encyclopedia.verify_revision"
        )
    )


def can_review_contribution(user, contribution):
    """
    Check reviewer eligibility for an existing contribution.

    The original contributor cannot independently verify
    their own contribution.
    """

    return (
        can_review(user)
        and user.pk != contribution.author_id
    )


def can_review_revision(user, revision):
    """
    Determine whether a reviewer may assess a specific revision.

    Prevent both the original contributor and the individual
    revision author from reviewing their own work.
    """

    if not can_review_contribution(
        user,
        revision.contribution,
    ):
        return False

    # Use the effective author to support historical revisions
    # that do not yet have an explicitly assigned revision author.
    return user.pk != revision.effective_author_id


def can_view_rejected_content(user, contribution):
    """
    Determine whether a user may inspect rejected content.

    General editing permission must not automatically grant
    access to rejected scientific information.
    """

    if not can_contribute(user):
        return False

    # Allow the original contributor to inspect rejected work.
    if user.pk == contribution.author_id:
        return True

    # Authorised reviewers retain access for moderation purposes.
    return can_review(user)


def can_view_rejected_revision(user, revision):
    """
    Allow the responsible revision author to inspect their own
    rejected revision without exposing other rejected revisions.
    """

    if not can_contribute(user):
        return False

    if user.pk == revision.effective_author_id:
        return True

    return can_view_rejected_content(
        user,
        revision.contribution,
    )