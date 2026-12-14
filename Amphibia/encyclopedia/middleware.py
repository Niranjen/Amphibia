"""
Amphibia security middleware.

Provides application-level rate limiting, browser security
headers and protection against caching sensitive responses.
"""

import logging
import time

from django.core.cache import cache
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers
from django.utils.crypto import salted_hmac


# Record operational errors without exposing them to visitors.
logger = logging.getLogger(__name__)


class RateLimitMiddleware:
    """
    Apply fixed-window rate limits to selected POST requests.

    Each rule contains:
        Operation name, maximum requests, window duration in seconds.
    """

    RULES = {
        # Login endpoints share the same authentication budget.
        "login": ("authentication", 10, 300),
        "admin:login": ("authentication", 10, 300),

        # Limit automated account creation.
        "encyclopedia:register": ("registration", 5, 3600),

        # Allow community species creation while limiting spam.
        "encyclopedia:add_species": ("species_creation", 10, 3600),

        # Publication and editing share one contribution budget.
        "encyclopedia:contribute": ("contribution", 20, 3600),
        "encyclopedia:edit": ("contribution", 20, 3600),

        # Limit repeated scientific review submissions.
        "encyclopedia:review": ("review", 60, 3600),
    }

    def __init__(self, get_response):
        """Store the next middleware or view callable."""

        self.get_response = get_response

    def __call__(self, request):
        """Continue normal Django request processing."""

        return self.get_response(request)

    @staticmethod
    def _get_identity(request, operation):
        """
        Determine the identity used for rate limiting.

        Authentication and registration are limited by network
        address. Authenticated contributions are limited by account.
        """

        # Do not trust client-supplied X-Forwarded-For headers.
        address = request.META.get(
            "REMOTE_ADDR",
            "unknown",
        )

        # Apply address-based limits to authentication operations.
        if operation in {"authentication", "registration"}:
            return f"address:{address}"

        # Apply account-based limits to authenticated contributions.
        user = getattr(request, "user", None)

        if (
            user is not None
            and user.is_authenticated
            and user.is_active
        ):
            return f"user:{user.pk}"

        # Use the network address for unauthenticated requests.
        return f"address:{address}"

    @staticmethod
    def _get_cache_key(operation, identity, bucket):
        """
        Generate a cache key without storing raw account identifiers
        or network addresses in the key.
        """

        # Use Django's secret-backed HMAC implementation.
        identity_hash = salted_hmac(
            "amphibia-rate-limit",
            identity,
            algorithm="sha256",
        ).hexdigest()

        return (
            f"amphibia:rate:"
            f"{operation}:{bucket}:{identity_hash}"
        )

    @staticmethod
    def _increment_counter(key, timeout):
        """
        Create or increment a rate-limit counter.

        Production requires a shared Redis cache so that requests
        handled by different workers share the same counter.
        """

        # Create the counter only when it does not already exist.
        created = cache.add(
            key,
            1,
            timeout=timeout,
        )

        if created:
            return 1

        # Increment the existing counter.
        return cache.incr(key)

    @staticmethod
    def _unavailable_response():
        """
        Reject protected requests when rate limiting is unavailable.

        Failing closed prevents unlimited protected operations
        during a cache service failure.
        """

        response = HttpResponse(
            "This operation is temporarily unavailable. "
            "Please try again later.",
            status=503,
            content_type="text/plain",
        )

        # Prevent temporary service errors from being cached.
        add_never_cache_headers(response)

        return response

    @staticmethod
    def _rate_limit_response(retry_after):
        """Return an HTTP 429 response when a limit is exceeded."""

        response = HttpResponse(
            "Too many requests. Please try again later.",
            status=429,
            content_type="text/plain",
        )

        # Inform the client when another attempt may be made.
        response["Retry-After"] = str(retry_after)

        # Do not cache rate-limit responses.
        add_never_cache_headers(response)

        return response

    def process_view(
        self,
        request,
        view_func,
        view_args,
        view_kwargs,
    ):
        """
        Apply rate limiting before the selected view executes.
        """

        # Public article reading and searching remain unrestricted
        # by these application-level write limits.
        if request.method != "POST":
            return None

        # Retrieve the resolved URL information.
        route = request.resolver_match

        if route is None:
            return None

        # Retrieve the rule associated with the requested endpoint.
        rule = self.RULES.get(route.view_name)

        # Continue normally when no rate-limit rule exists.
        if rule is None:
            return None

        operation, maximum, window = rule

        # Determine the account or network identity.
        identity = self._get_identity(
            request,
            operation,
        )

        # Calculate the current fixed time window.
        now = int(time.time())

        bucket = now // window

        # Calculate the remaining duration of the current window.
        retry_after = window - (now % window)

        # Generate the counter key.
        key = self._get_cache_key(
            operation,
            identity,
            bucket,
        )

        try:

            # Keep the counter briefly beyond the window boundary
            # to reduce expiry-related conflicts.
            count = self._increment_counter(
                key,
                timeout=retry_after + 5,
            )

        except Exception:

            # Do not expose cache credentials, network addresses
            # or internal exception details to website visitors.
            logger.error(
                "Amphibia rate-limit cache is unavailable."
            )

            return self._unavailable_response()

        # Reject requests exceeding the configured operation limit.
        if count > maximum:

            return self._rate_limit_response(
                retry_after
            )

        # Permit the request to continue to the corresponding view.
        return None


class BrowserSecurityMiddleware:
    """
    Apply browser security policies to Amphibia responses.

    The public encyclopedia does not require JavaScript,
    external fonts, advertising scripts or third-party analytics.
    """

    # Restrict resources that public encyclopedia pages may load.
    CONTENT_SECURITY_POLICY = (
        "default-src 'self'; "
        "script-src 'none'; "
        "style-src 'self'; "
        "img-src 'self'; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'none'; "
        "frame-ancestors 'none'; "
        "form-action 'self'; "
        "media-src 'none'; "
        "worker-src 'none'; "
        "manifest-src 'none'"
    )

    # Disable browser capabilities that Amphibia does not require.
    PERMISSIONS_POLICY = (
        "camera=(), "
        "microphone=(), "
        "geolocation=(), "
        "payment=(), "
        "usb=(), "
        "serial=(), "
        "bluetooth=()"
    )

    # Avoid caching authentication and publication interfaces.
    PRIVATE_ROUTES = {
        "login",
        "logout",
        "admin:login",
        "encyclopedia:register",
        "encyclopedia:add_species",
        "encyclopedia:contribute",
        "encyclopedia:edit",
        "encyclopedia:review",
    }

    def __init__(self, get_response):
        """Store the next middleware or view callable."""

        self.get_response = get_response

    def __call__(self, request):
        """
        Process the request and apply browser security headers
        to the resulting response.
        """

        # Allow Django to process the incoming request.
        response = self.get_response(request)

        # Retrieve the resolved URL information when available.
        route = request.resolver_match

        route_name = (
            route.view_name
            if route is not None
            else None
        )

        # Django Admin requires JavaScript and additional resources.
        is_admin = (
            route is not None
            and route.namespace == "admin"
        )

        # Apply the restrictive policy to public encyclopedia pages.
        if not is_admin:

            response.headers.setdefault(
                "Content-Security-Policy",
                self.CONTENT_SECURITY_POLICY,
            )

        # Restrict unnecessary browser capabilities.
        response.headers.setdefault(
            "Permissions-Policy",
            self.PERMISSIONS_POLICY,
        )

        # Prevent browsers from guessing response content types.
        response.headers.setdefault(
            "X-Content-Type-Options",
            "nosniff",
        )

        # Prevent Amphibia from being embedded in external frames.
        response.headers.setdefault(
            "X-Frame-Options",
            "DENY",
        )

        # Prevent internal page addresses from being disclosed
        # to external reference websites.
        response.headers.setdefault(
            "Referrer-Policy",
            "same-origin",
        )

        # Retrieve the authenticated user when available.
        user = getattr(
            request,
            "user",
            None,
        )

        is_authenticated = (
            user is not None
            and user.is_authenticated
        )

        # Prevent sensitive pages from being stored in browser
        # caches or shared intermediary caches.
        if (
            is_authenticated
            or is_admin
            or route_name in self.PRIVATE_ROUTES
            or request.method == "POST"
            or response.status_code >= 400
        ):

            add_never_cache_headers(response)

        return response