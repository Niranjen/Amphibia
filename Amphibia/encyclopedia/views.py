from django.shortcuts import render

"""
Amphibia website controllers.

Views coordinate forms, permissions, service operations
and rendered HTML responses.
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
)

from .models import (
    Species,
    Contribution,
    Revision,
)

from .permissions import (
    can_edit,
    can_review_contribution,
)

from .selectors import (
    search_species,
    current_revisions,
    contribution_history,
)

from .services import (
    publish_contribution,
    revise_contribution,
    review_contribution,
)


@require_safe
def home(request):
    """
    Display the searchable species directory.

    GET and HEAD requests are permitted.
    """

    # Limit the length of user-controlled search input.
    query = request.GET.get("q", "")[:200]

    # Retrieve matching species using the selector layer.
    species = search_species(query)

    # Avoid rendering the entire database on a single page.
    paginator = Paginator(species, 24)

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
    Display a frog species and its current scientific contributions.
    """

    # Return HTTP 404 when the species does not exist.
    species = get_object_or_404(
        Species,
        slug=slug,
    )

    # Retrieve the latest non-rejected contributions.
    revisions = current_revisions(species)

    # Limit how many contributions are displayed per page.
    page = Paginator(
        revisions,
        25,
    ).get_page(
        request.GET.get("page")
    )

    facts = []

    for revision in page:

        # These permissions determine which buttons are displayed.
        # Services separately enforce the same permissions.
        facts.append(
            {
                "revision": revision,

                "can_edit": can_edit(
                    request.user,
                    revision.contribution,
                ),

                "can_review": (
                    revision.status == "unreviewed"

                    and can_review_contribution(
                        request.user,
                        revision.contribution,
                    )
                ),
            }
        )

    # Authors must still be able to locate their rejected
    # contributions and submit corrected revisions.
    own_contributions = []

    if request.user.is_authenticated:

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
    Register a normal contributor account.
    """

    # Existing users do not need another registration form.
    if request.user.is_authenticated:

        return redirect("encyclopedia:home")

    if request.method == "POST":

        # Validate the submitted username and password.
        form = RegistrationForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    # Django hashes passwords automatically.
                    user = form.save()

            except IntegrityError:

                # Handle a possible concurrent registration
                # using the same username.
                form.add_error(
                    None,
                    "The account could not be created. "
                    "Please choose another username and try again.",
                )

            else:

                # Django manages session creation and rotation.
                login(request, user)

                messages.success(
                    request,
                    "Welcome to Amphibia.",
                )

                return redirect("encyclopedia:home")

    else:

        form = RegistrationForm()

    return render(
        request,
        "registration/register.html",
        {"form": form},
    )


@login_required
@require_http_methods(["GET", "POST"])
def add_contribution(request, slug):
    """
    Publish a scientific contribution with mandatory references.
    """

    species = get_object_or_404(
        Species,
        slug=slug,
    )

    if request.method == "POST":

        form = ContributionForm(request.POST)

        if form.is_valid():

            try:

                # The author comes from the authenticated session,
                # not from a value provided by the browser.
                publish_contribution(
                    user=request.user,
                    species=species,
                    data=form.cleaned_data,
                )

            except ValidationError as error:

                # Display validation errors without exposing
                # database internals or a traceback.
                form.add_error(
                    None,
                    error.messages,
                )

            else:

                messages.success(
                    request,
                    "Contribution published. Awaiting review.",
                )

                # Redirect after POST to prevent accidental
                # resubmission when the page is refreshed.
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
    Create a new revision of an existing contribution.
    """

    contribution = get_object_or_404(

        Contribution.objects.select_related("species"),

        pk=pk,
    )

    # Prevent insecure direct object reference (IDOR) attacks.
    # Changing the ID in the URL must not grant editing access.
    if not can_edit(request.user, contribution):

        raise PermissionDenied

    # Retrieve the current revision without modifying it.
    current = contribution.revisions.latest("number")

    if request.method == "POST":

        form = EditContributionForm(request.POST)

        if form.is_valid():

            try:

                revise_contribution(
                    user=request.user,
                    contribution=contribution,

                    # Detect an outdated editing form.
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

        # Initialise the form using the currently stored revision.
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
    Allow an authorised reviewer to assess a contribution.
    """

    revision = get_object_or_404(

        Revision.objects.select_related(
            "contribution",
            "contribution__species",
            "contribution__author",
            "review",
        ),

        pk=pk,
    )

    # An ordinary account cannot access the review interface.
    # Reviewers are also prohibited from reviewing their own facts.
    if not can_review_contribution(
        request.user,
        revision.contribution,
    ):

        raise PermissionDenied

    if request.method == "POST":

        form = ReviewForm(request.POST)

        if form.is_valid():

            try:

                # The service performs the final permission,
                # revision and duplicate-review checks.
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

        current = revision.contribution.revisions.latest("number")

        # Do not display a review form for outdated or reviewed facts.
        if (
            current.pk != revision.pk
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
    Display the historical versions of a contribution.

    Rejected content is concealed from ordinary public visitors.
    The author and authorised reviewers retain access.
    """

    contribution = get_object_or_404(

        Contribution.objects.select_related(
            "species",
            "author",
        ),

        pk=pk,
    )

    # Determine whether the requesting user owns the contribution.
    author_access = can_edit(
        request.user,
        contribution,
    )

    # Restrict visibility of rejected content.
    show_rejected_content = (

        author_access

        or can_review_contribution(
            request.user,
            contribution,
        )
    )

    # Paginate the revision history to limit response size.
    page = Paginator(

        contribution_history(contribution),

        25,

    ).get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "encyclopedia/history.html",
        {
            "contribution": contribution,
            "revisions": page,
            "page": page,
            "can_edit": author_access,
            "show_rejected_content": show_rejected_content,
        },
    )
