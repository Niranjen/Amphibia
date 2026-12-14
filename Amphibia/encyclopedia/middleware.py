"""
Amphibia security middleware.

Provides application-level rate limiting, browser security headers
and additional protection for authenticated responses.
"""

import logging
import time

from django.core.cache import cache

from django.http import HttpResponse

from django.utils.crypto import salted_hmac


# Use Python's logging system for operational errors.
logger = logging.getLogger(__name__)


class RateLimitMiddleware:
    """
    Apply fixed-window rate limits to selected POST requests.

    Limits are represented as:

        (maximum requests, window duration in seconds)
    """

    RULES = {

        # Login endpoints share the same authentication budget.
        "login": ("authentication", 10, 300),

        "admin:login": ("authentication", 10, 300),

        # Limit automated account creation.
        "encyclopedia:register": ("registration", 5, 3600),

        # Publication and editing share one contribution budget.
        "encyclopedia:contribute": ("contribution", 20, 3600),

        "encyclopedia:edit": ("contribution", 20, 3600),

        # Limit repeated review submissions.
        "encyclopedia:review": ("review", 60, 3600),
    }

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        return self.get_response(request)

    def process_view(
        self,
        request,
        view_func,
        view_args,
        view_kwargs,
    ):
        """
        Execute rate limiting before the selected view runs.
        """

        # Read-only requests are not subject to these write limits.
        if request.method != "POST":
            return None

        # Retrieve the resolved Django URL name.
        route = request.resolver_match.view_name

        rule = self.RULES.get(route)

        # Ignore routes without an application-level rule.
        if rule is None:
            return None

        operation, maximum, window = rule

        # Do not trust arbitrary X-Forwarded-For headers.
        # Those headers can be manipulated by clients unless
        # sanitised by a correctly configured reverse proxy.
        address = request.META.get(
            "REMOTE_ADDR",
            "unknown",
        )

        # Authentication and registration are limited by address.
        if operation in {"authentication", "registration"}:

            identity = f"address:{address}"

        # Authenticated publication is limited per account.
        elif request.user.is_authenticated:

            identity = f"user:{request.user.pk}"

        else:

            identity = f"address:{address}"

        # Determine the current fixed time window.
        now = int(time.time())

        bucket = now // window

        # Hash the identity so raw addresses are not used as cache keys.
        identity_hash = salted_hmac(
            "amphibia-rate-limit",
            identity,
            algorithm="sha256",
        ).hexdigest()

        key = (
            f"amphibia:rate:"
            f"{operation}:{bucket}:{identity_hash}"
        )

        try:

            # Atomically create the counter when it does not exist.
            created = cache.add(
                key,
                1,
                timeout=window + 5,
            )

            if created:

                count = 1

            else:

                # Increment the existing counter.
                count = cache.incr(key)

        except Exception:

            # Protected operations fail closed if the rate limiter
            # is unavailable rather than allowing unlimited attempts.
            logger.error(
                "Amphibia rate-limit cache is unavailable."
            )

            return HttpResponse(
                "This operation is temporarily unavailable.",
                status=503,
                content_type="text/plain",
            )

        # Reject requests that exceed the configured limit.
        if count > maximum:

            retry_after = window - (now % window)

            response = HttpResponse(
                "Too many requests. Please try again later.",
                status=429,
                content_type="text/plain",
            )

            response["Retry-After"] = str(retry_after)

            response["Cache-Control"] = "no-store"

            return response

        # Continue normal request processing.
        return None


class BrowserSecurityMiddleware:
    """
    Add restrictive security headers to public Amphibia pages.
    """

    # The public website does not require JavaScript.
    CONTENT_SECURITY_POLICY = (
        "default-src 'self'; "
        "script-src 'none'; "
        "style-src 'self'; "
        "img-src 'self'; "
        "object-src 'none'; "
        "base-uri 'none'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    )

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        # Allow Django to process the request normally.
        response = self.get_response(request)

        route = request.resolver_match

        # Django's administration interface requires JavaScript.
        # Do not apply the public site's script prohibition to it.
        is_admin = (
            route is not None
            and route.namespace == "admin"
        )

        if not is_admin:

            response.headers.setdefault(
                "Content-Security-Policy",
                self.CONTENT_SECURITY_POLICY,
            )

        # Disable browser features Amphibia does not require.
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=()",
        )

        # Prevent authenticated pages from being stored in shared
        # caches or unnecessarily retained by browser caches.
        user = getattr(request, "user", None)

        if user is not None and user.is_authenticated:

            response["Cache-Control"] = "private, no-store"

        return response