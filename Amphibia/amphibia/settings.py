"""
Django settings for Amphibia.

SQLite and local memory caching are used during development.
PostgreSQL and Redis are used in production.

Sensitive credentials are retrieved from environment variables
and must never be committed to GitHub.
"""

import os
from pathlib import Path


# Determine the root directory of the project.
BASE_DIR = Path(__file__).resolve().parent.parent


# Disable debug mode by default to prevent exposing internal information.
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"


# Retrieve the cryptographic secret key from the environment.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")

# Prevent the application from starting without a secret key.
if not SECRET_KEY:
    raise RuntimeError(
        "DJANGO_SECRET_KEY must be configured."
    )

# Reject obviously unsuitable secret keys.
if (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.startswith("django-insecure-")
):
    raise RuntimeError(
        "A strong Django secret key is required."
    )


# Define the hostnames permitted to access the application.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1"
    ).split(",")
    if host.strip()
]

# Require explicitly configured hostnames in production.
if not DEBUG:

    if not os.environ.get("DJANGO_ALLOWED_HOSTS"):
        raise RuntimeError(
            "DJANGO_ALLOWED_HOSTS must be configured."
        )

    # Prevent unrestricted hostname acceptance.
    if not ALLOWED_HOSTS or any(
        "*" in host or host.startswith(".")
        for host in ALLOWED_HOSTS
    ):
        raise RuntimeError(
            "Production hosts must be explicitly configured."
        )


# Register Django's built-in applications and the encyclopedia.
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "encyclopedia",
]


# Configure request processing and application security.
MIDDLEWARE = [
    # Enforce HTTPS and Django's standard security protections.
    "django.middleware.security.SecurityMiddleware",

    # Apply additional browser security headers.
    "encyclopedia.middleware.BrowserSecurityMiddleware",

    # Manage authenticated user sessions.
    "django.contrib.sessions.middleware.SessionMiddleware",

    # Handle standard HTTP request and response behaviour.
    "django.middleware.common.CommonMiddleware",

    # Protect against cross-site request forgery attacks.
    "django.middleware.csrf.CsrfViewMiddleware",

    # Associate incoming requests with authenticated users.
    "django.contrib.auth.middleware.AuthenticationMiddleware",

    # Display temporary success, warning and error messages.
    "django.contrib.messages.middleware.MessageMiddleware",

    # Prevent external websites from embedding Amphibia in frames.
    "django.middleware.clickjacking.XFrameOptionsMiddleware",

    # Limit repeated authentication, registration,
    # contribution and scientific review requests.
    "encyclopedia.middleware.RateLimitMiddleware",
]


# Specify the application's main URL configuration.
ROOT_URLCONF = "amphibia.urls"


# Configure Django's HTML template engine.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",

        # Locate the project's HTML templates.
        "DIRS": [
            BASE_DIR / "templates",
        ],

        # Allow templates within registered applications.
        "APP_DIRS": True,

        "OPTIONS": {
            "context_processors": [

                # Make HTTP request information available to templates.
                "django.template.context_processors.request",

                # Provide authenticated user information.
                "django.contrib.auth.context_processors.auth",

                # Provide application notifications.
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# Configure the application's server entry points.
WSGI_APPLICATION = "amphibia.wsgi.application"
ASGI_APPLICATION = "amphibia.asgi.application"


# Configure the database and cache according to the environment.
if DEBUG:

    # SQLite does not require an external database service.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",

            # Store the development database locally.
            "NAME": BASE_DIR / "db.sqlite3",

            "OPTIONS": {

                # Allow locked database operations time to complete.
                "timeout": 20,

                # Acquire a write reservation when transactions begin.
                "transaction_mode": "IMMEDIATE",
            },
        }
    }

    # Use local memory caching during development.
    CACHES = {
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),

            "LOCATION": "amphibia-development",
        }
    }

else:

    # PostgreSQL supports concurrent production database operations.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",

            # Retrieve database credentials from the environment.
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ["POSTGRES_USER"],
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "HOST": os.environ["POSTGRES_HOST"],

            "PORT": os.environ.get(
                "POSTGRES_PORT",
                "5432",
            ),

            # Reuse database connections for up to 60 seconds.
            "CONN_MAX_AGE": 60,

            # Check database connections before reuse.
            "CONN_HEALTH_CHECKS": True,

            "OPTIONS": {

                # Encrypt the connection and verify the server identity.
                "sslmode": "verify-full",
            },
        }
    }

    # Retrieve the secured Redis connection URL.
    REDIS_URL = os.environ["REDIS_URL"]

    # Require an encrypted Redis connection in production.
    if not REDIS_URL.startswith("rediss://"):
        raise RuntimeError(
            "Production Redis connections must use TLS."
        )

    # Use shared caching across production application workers.
    CACHES = {
        "default": {
            "BACKEND": (
                "django.core.cache.backends.redis.RedisCache"
            ),

            "LOCATION": REDIS_URL,

            "OPTIONS": {

                # Require verification of the Redis TLS certificate.
                "ssl_cert_reqs": "required",
                "ssl_check_hostname": True,
            },
        }
    }


# Configure password validation requirements.
AUTH_PASSWORD_VALIDATORS = [
    {
        # Prevent passwords resembling personal account information.
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        # Require passwords to contain at least 12 characters.
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),

        "OPTIONS": {
            "min_length": 12,
        },
    },
    {
        # Reject commonly used passwords.
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        # Reject passwords consisting entirely of numbers.
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# Configure authentication redirects.
LOGIN_URL = "login"

LOGIN_REDIRECT_URL = "encyclopedia:home"

LOGOUT_REDIRECT_URL = "encyclopedia:home"


# Use British English throughout the application.
LANGUAGE_CODE = "en-gb"


# Store application timestamps using Coordinated Universal Time.
TIME_ZONE = "UTC"


# Enable internationalisation and timezone-aware timestamps.
USE_I18N = True

USE_TZ = True


# Define the URL used to serve static resources.
STATIC_URL = "/static/"


# Locate project stylesheets and other static resources.
STATICFILES_DIRS = [
    BASE_DIR / "static",
]


# Specify where production static resources are collected.
STATIC_ROOT = BASE_DIR / "staticfiles"


# Use automatically generated large integer primary keys.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Limit non-file request data to 256 KiB.
DATA_UPLOAD_MAX_MEMORY_SIZE = 256 * 1024


# Prevent requests containing excessive numbers of form fields.
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200


# Prevent JavaScript from accessing session cookies.
SESSION_COOKIE_HTTPONLY = True


# Prevent JavaScript from accessing CSRF cookies.
# Amphibia uses server-rendered CSRF form tokens.
CSRF_COOKIE_HTTPONLY = True


# Restrict cookie transmission during cross-site requests.
SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SAMESITE = "Lax"


# Require encrypted cookie transmission in production.
SESSION_COOKIE_SECURE = not DEBUG

CSRF_COOKIE_SECURE = not DEBUG


# Expire inactive browser sessions after the configured lifetime.
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7


# Redirect HTTP requests to HTTPS in production.
SECURE_SSL_REDIRECT = not DEBUG


# Prevent browsers from interpreting unexpected content types.
SECURE_CONTENT_TYPE_NOSNIFF = True


# Prevent internal page addresses from leaking to external websites.
SECURE_REFERRER_POLICY = "same-origin"


# Prevent external websites from embedding Amphibia in frames.
X_FRAME_OPTIONS = "DENY"


# Enable HTTP Strict Transport Security after HTTPS is configured.
SECURE_HSTS_SECONDS = (
    0
    if DEBUG
    else int(
        os.environ.get("DJANGO_HSTS_SECONDS", "0")
    )
)


# Do not automatically apply HSTS to unrelated subdomains.
SECURE_HSTS_INCLUDE_SUBDOMAINS = False


# HSTS preloading requires a deliberate deployment decision.
SECURE_HSTS_PRELOAD = False

# ==========================================
# Request size limitations
# ==========================================

# Limit non-file request data to 256 KiB.
DATA_UPLOAD_MAX_MEMORY_SIZE = 256 * 1024

# Prevent requests containing excessive numbers of form fields.
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200


# ==========================================
# Cookie and browser security
# ==========================================

# Prevent JavaScript from reading session cookies.
SESSION_COOKIE_HTTPONLY = True

# Public forms use server-rendered CSRF tokens.
CSRF_COOKIE_HTTPONLY = True

# Restrict cross-site cookie transmission.
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Require HTTPS for cookies outside local development.
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# Redirect production HTTP requests to HTTPS.
SECURE_SSL_REDIRECT = not DEBUG

# Prevent browsers from guessing response content types.
SECURE_CONTENT_TYPE_NOSNIFF = True

# Avoid exposing internal URLs to external websites.
SECURE_REFERRER_POLICY = "same-origin"

# Prevent embedding Amphibia inside external frames.
X_FRAME_OPTIONS = "DENY"


# Database and cache configuration


if DEBUG:

    # Use SQLite for local development.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {
                "timeout": 20,
                "transaction_mode": "IMMEDIATE",
            },
        }
    }

    # Local cache supports development without Redis.
    CACHES = {
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "amphibia-development",
        }
    }

else:

    # Use PostgreSQL for concurrent production operations.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",

            # Retrieve database credentials from the environment.
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ["POSTGRES_USER"],
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "HOST": os.environ["POSTGRES_HOST"],

            "PORT": os.environ.get(
                "POSTGRES_PORT",
                "5432",
            ),

            # Reuse database connections where appropriate.
            "CONN_MAX_AGE": 60,

            "CONN_HEALTH_CHECKS": True,

            "OPTIONS": {

                # Verify the database server's TLS certificate.
                # PostgreSQL's trusted CA must be configured.
                "sslmode": "verify-full",
            },
        }
    }

    # Share rate-limit counters between production workers.
    CACHES = {
        "default": {
            "BACKEND": (
                "django.core.cache.backends.redis.RedisCache"
            ),

            # Must point to a secured Redis deployment.
            "LOCATION": os.environ["REDIS_URL"],
        }
    }



# HTTPS transport security


# Enable HSTS only after confirming the production domain
# has a correctly configured and working HTTPS deployment.
SECURE_HSTS_SECONDS = (

    0

    if DEBUG

    else int(
        os.environ.get("DJANGO_HSTS_SECONDS", "0")
    )
)

# Do not automatically apply HSTS to unrelated subdomains.
SECURE_HSTS_INCLUDE_SUBDOMAINS = False

# Preloading requires a deliberate deployment decision.
SECURE_HSTS_PRELOAD = False