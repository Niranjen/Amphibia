"""
Amphibia website controllers.

Views coordinate forms, permissions, service operations
and rendered HTML responses.

Scientific publication and verification rules are enforced
through the service layer.
"""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.core.paginator import Paginator
from django.db import IntegrityError, transaction

from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)

from django.views.decorators.http import (
    require_http_methods,
    require_safe,
)

from .forms import (
    RegistrationForm,
    ContributionForm,
    EditContributionForm,
    ReviewForm,
    SpeciesSubmissionForm,
)

from .models import (
    Species,
    Contribution,
    Revision,
    ReviewDecision,
)

from .permissions import (
    can_edit,
    can_review,
    can_review_contribution,
)

from .selectors import (
    search_species,
    current_revisions,
    contribution_history,
)

from .services import (
    publish_species,
    publish_contribution,
    revise_contribution,
    review_contribution,
)


def _can_review_revision(user, revision):
    """
    Determine whether a user may review a particular revision.

    Both the original contributor and the individual revision
    author are prohibited from reviewing their own work.
    """

    return (
        can_review_contribution(
            user,
            revision.contribution,
        )
        and user.pk != revision.effective_author_id
    )


def _can_view_rejected_content(user, contribution):
    """
    Restrict access to rejected scientific content.

    Editing permission alone must not grant access to
    rejected content when collaborative editing is introduced.
    """

    if not user.is_authenticated or not user.is_active:
        return False

    # Allow the original contributor to inspect rejected work.
    if user.pk == contribution.author_id:
        return True

    # Allow authorised reviewers to inspect rejected content.
    return can_review(user)


@require_safe
def home(request):
    """
    Display the searchable species directory.

    Anyone can access the homepage without an account.
    Only GET and HEAD requests are permitted.
    """

    # Limit user-controlled search input.
    query = request.GET.get("q", "").strip()[:200]

    # Retrieve matching species through the selector layer.
    species = search_species(query)

    # Limit the number of species displayed on each page.
    paginator = Paginator(species, 24)

    # Handle missing or invalid page numbers safely.
    page = paginator.get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "encyclopedia/home.html",
        {
            "page": page,
            "query": query,
            "species_count": Species.objects.count(),
        },
    )


@require_safe
def species_detail(request, slug):
    """
    Display a frog species and its scientific contributions.

    Articles are publicly accessible without authentication.
    """

    # Return HTTP 404 when the species does not exist.
    species = get_object_or_404(
        Species,
        slug=slug,
    )

    # Retrieve the current non-rejected scientific revisions.
    revisions = current_revisions(species)

    # Retrieve revision authors without unnecessary queries.
    revisions = revisions.select_related("author")

    # Limit the number of contributions displayed per page.
    paginator = Paginator(revisions, 25)

    page = paginator.get_page(
        request.GET.get("page")
    )

    facts = []

    # Determine which actions are available for each contribution.
    for revision in page:

        facts.append(
            {
                "revision": revision,

                # Determine whether the user may edit this fact.
                "can_edit": can_edit(
                    request.user,
                    revision.contribution,
                ),

                # Only authorised independent reviewers may
                # review contributions awaiting assessment.
                "can_review": (
                    revision.status == "unreviewed"
                    and _can_review_revision(
                        request.user,
                        revision,
                    )
                ),
            }
        )

    own_contributions = []

    # Allow contributors to locate their previous submissions,
    # including contributions that have been rejected.
    if (
        request.user.is_authenticated
        and request.user.is_active
    ):

        own_contributions = (
            species.contributions
            .filter(author=request.user)
            .order_by("-created_at", "-pk")[:50]
        )

    return render(
        request,
        "encyclopedia/species.html",
        {
            "species": species,
            "facts": facts,
            "page": page,
            "own_contributions": own_contributions,
        },
    )


@require_http_methods(["GET", "POST"])
def register(request):
    """
    Register an ordinary Amphibia contributor account.
    """

    # Existing authenticated users do not need another account.
    if request.user.is_authenticated:
        return redirect("encyclopedia:home")

    if request.method == "POST":

        # Validate registration details and passwords.
        form = RegistrationForm(request.POST)

        if form.is_valid():

            try:

                # Prevent incomplete account creation.
                with transaction.atomic():

                    # Django securely hashes the password.
                    user = form.save()

            except IntegrityError:

                # Handle conflicting account registrations
                # without exposing internal database details.
                form.add_error(
                    None,
                    "The account could not be created. "
                    "Please choose another username and try again.",
                )

            else:

                # Django manages authenticated session creation.
                login(request, user)

                messages.success(
                    request,
                    "Welcome to Amphibia.",
                )

                return redirect(
                    "encyclopedia:home"
                )

    else:

        # Display an empty registration form.
        form = RegistrationForm()

    return render(
        request,
        "registration/register.html",
        {
            "form": form,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def add_species(request):
    """
    Allow any registered contributor to create a species article.

    Administrator privileges and prior scientific approval
    are not required.

    Every new species article must contain a sourced
    scientific contribution.
    """

    # Prevent disabled accounts from accessing publication.
    if not request.user.is_active:
        raise PermissionDenied

    if request.method == "POST":

        # Validate species information and mandatory references.
        form = SpeciesSubmissionForm(request.POST)

        if form.is_valid():

            try:

                # The service creates the species and its initial
                # scientific contribution in one transaction.
                species = publish_species(
                    user=request.user,
                    data=form.cleaned_data,
                )

            except ValidationError as error:

                # Display validation failures without exposing
                # internal application information.
                form.add_error(
                    None,
                    error.messages,
                )

            except IntegrityError:

                # Handle conflicting or simultaneous submissions.
                form.add_error(
                    None,
                    "The species could not be published. "
                    "Please check whether an article already exists.",
                )

            else:

                # New species contributions remain unreviewed.
                messages.success(
                    request,
                    "Species article published successfully. "
                    "The initial contribution is awaiting review.",
                )

                # Redirect to the newly created species article.
                return redirect(
                    "encyclopedia:species",
                    slug=species.slug,
                )

    else:

        # Display an empty species publication form.
        form = SpeciesSubmissionForm()

    return render(
        request,
        "encyclopedia/species_form.html",
        {
            "form": form,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def add_contribution(request, slug):
    """
    Allow registered contributors to publish scientific facts
    under any existing species article.
    """

    if not request.user.is_active:
        raise PermissionDenied

    # Retrieve the requested species.
    species = get_object_or_404(
        Species,
        slug=slug,
    )

    if request.method == "POST":

        # Validate the submitted information and references.
        form = ContributionForm(request.POST)

        if form.is_valid():

            try:

                # Determine authorship from the authenticated
                # account rather than submitted form values.
                publish_contribution(
                    user=request.user,
                    species=species,
                    data=form.cleaned_data,
                )

            except ValidationError as error:

                form.add_error(
                    None,
                    error.messages,
                )

            except IntegrityError:

                # Avoid exposing internal database errors.
                form.add_error(
                    None,
                    "The contribution could not be published. "
                    "Please try again.",
                )

            else:

                messages.success(
                    request,
                    "Contribution published. Awaiting review.",
                )

                # Redirect after publication to prevent accidental
                # resubmission when the browser refreshes.
                return redirect(
                    "encyclopedia:species",
                    slug=species.slug,
                )

    else:

        form = ContributionForm()

    return render(
        request,
        "encyclopedia/contribution.html",
        {
            "form": form,
            "species": species,
            "heading": "Add scientific contribution",
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def edit_contribution(request, pk):
    """
    Create a new revision of an existing scientific contribution.

    Previous revisions and scientific reviews are preserved.
    Editing a verified fact does not transfer verification
    to the new revision.
    """

    if not request.user.is_active:
        raise PermissionDenied

    # Retrieve the contribution and its associated species.
    contribution = get_object_or_404(
        Contribution.objects.select_related(
            "species",
            "author",
        ),
        pk=pk,
    )

    # Enforce editing permissions on the server.
    if not can_edit(
        request.user,
        contribution,
    ):
        raise PermissionDenied

    # Retrieve the latest revision without modifying it.
    current = (
        contribution.revisions
        .select_related("author", "review")
        .order_by("-number")
        .first()
    )

    # Handle incomplete contribution records safely.
    if current is None:

        messages.error(
            request,
            "This contribution is unavailable.",
        )

        return redirect(
            "encyclopedia:species",
            slug=contribution.species.slug,
        )

    # Prevent unauthorised access to rejected content
    # through the editing interface.
    if (
        current.status == ReviewDecision.REJECTED
        and not _can_view_rejected_content(
            request.user,
            contribution,
        )
    ):
        raise PermissionDenied

    if request.method == "POST":

        # Validate the proposed scientific revision.
        form = EditContributionForm(request.POST)

        if form.is_valid():

            try:

                # The service checks editing permissions,
                # revision numbering and reference validity.
                revise_contribution(
                    user=request.user,
                    contribution=contribution,

                    # Prevent outdated forms from overwriting
                    # more recent scientific contributions.
                    expected_number=form.cleaned_data[
                        "expected_number"
                    ],

                    data=form.cleaned_data,
                )

            except ValidationError as error:

                form.add_error(
                    None,
                    error.messages,
                )

            except IntegrityError:

                # Handle possible conflicting database operations.
                form.add_error(
                    None,
                    "The revision could not be published. "
                    "Reload the page and try again.",
                )

            else:

                messages.success(
                    request,
                    "New revision published. Review required.",
                )

                return redirect(
                    "encyclopedia:species",
                    slug=contribution.species.slug,
                )

    else:

        # Populate the editing form with the current revision.
        form = EditContributionForm(
            initial={
                "category": current.category,
                "text": current.text,
                "source_title": current.source_title,
                "source_url": current.source_url,

                # Display additional references on separate lines.
                "extra_sources": "\n".join(
                    current.extra_sources
                ),

                # Track the version being edited.
                "expected_number": current.number,
            }
        )

    return render(
        request,
        "encyclopedia/contribution.html",
        {
            "form": form,
            "species": contribution.species,
            "heading": "Edit scientific contribution",
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def review_revision(request, pk):
    """
    Allow an authorised reviewer to assess a scientific revision.

    Reviewers cannot assess their own scientific contributions
    or revisions they personally authored.
    """

    if not request.user.is_active:
        raise PermissionDenied

    # Retrieve the revision and associated scientific records.
    revision = get_object_or_404(
        Revision.objects.select_related(
            "author",
            "contribution",
            "contribution__species",
            "contribution__author",
            "review",
        ),
        pk=pk,
    )

    # Enforce reviewer permissions and independence.
    if not _can_review_revision(
        request.user,
        revision,
    ):
        raise PermissionDenied

    # Determine the latest revision of the contribution.
    current = (
        revision.contribution.revisions
        .order_by("-number")
        .first()
    )

    # Prevent reviewing outdated or previously reviewed revisions.
    if (
        current is None
        or current.pk != revision.pk
        or revision.status != "unreviewed"
    ):

        messages.info(
            request,
            "This revision is no longer available for review.",
        )

        return redirect(
            "encyclopedia:history",
            pk=revision.contribution_id,
        )

    if request.method == "POST":

        # Validate the scientific review decision and justification.
        form = ReviewForm(request.POST)

        if form.is_valid():

            try:

                # The service repeats permission and revision
                # checks within a database transaction.
                review_contribution(
                    user=request.user,
                    revision=revision,
                    decision=form.cleaned_data["decision"],
                    notes=form.cleaned_data["notes"],
                )

            except ValidationError as error:

                form.add_error(
                    None,
                    error.messages,
                )

            except IntegrityError:

                # Handle a possible simultaneous review submission.
                form.add_error(
                    None,
                    "The review could not be recorded. "
                    "Please reload the page.",
                )

            else:

                messages.success(
                    request,
                    "Scientific review recorded.",
                )

                return redirect(
                    "encyclopedia:species",
                    slug=revision.contribution.species.slug,
                )

    else:

        form = ReviewForm()

    return render(
        request,
        "encyclopedia/review.html",
        {
            "form": form,
            "revision": revision,
        },
    )


@require_safe
def history(request, pk):
    """
    Display the historical revisions of a scientific contribution.

    Rejected content remains restricted to the original
    contributor and authorised reviewers.
    """

    # Retrieve the permanent contribution record.
    contribution = get_object_or_404(
        Contribution.objects.select_related(
            "species",
            "author",
        ),
        pk=pk,
    )

    # Determine editing permissions independently of
    # rejected-content visibility.
    editing_allowed = can_edit(
        request.user,
        contribution,
    )

    # Determine whether rejected scientific content may be shown.
    show_rejected_content = _can_view_rejected_content(
        request.user,
        contribution,
    )

    # Retrieve historical revisions and their individual authors.
    revisions = contribution_history(
        contribution
    ).select_related(
        "author",
        "contribution__author",
    )

    # Prevent excessively large revision history responses.
    paginator = Paginator(revisions, 25)

    page = paginator.get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "encyclopedia/history.html",
        {
            "contribution": contribution,
            "revisions": page,
            "page": page,
            "can_edit": editing_allowed,
            "show_rejected_content": show_rejected_content,
        },
    )