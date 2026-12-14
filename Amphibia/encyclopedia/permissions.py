def can_review(user):
    """
    Check whether the user is authorised to review
    scientific contributions.
    """

    return (
        user.is_authenticated
        and user.is_active
        and user.has_perm("encyclopedia.verify_revision")
    )


def can_edit(user, contribution):
    """Only the original contributor can edit a contribution."""

    return (
        user.is_authenticated
        and user.is_active
        and user.pk == contribution.author_id
    )


def can_review_contribution(user, contribution):
    """
    A reviewer must have the required permission
    and must not be the contribution's author.
    """

    return (
        can_review(user)
        and user.pk != contribution.author_id
    )