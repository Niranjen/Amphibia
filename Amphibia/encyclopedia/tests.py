from django.test import TestCase

"""
Automated tests for Amphibia.

Tests cover publication, verification, access control,
malicious input, transactions and revision integrity.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission

from django.core.cache import cache

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.test import (
    Client,
    TestCase,
    override_settings,
)

from django.urls import reverse

from .models import (
    Species,
    Contribution,
    Revision,
    Review,
    ReviewDecision,
    Category,
)

from .services import (
    publish_contribution,
    revise_contribution,
    review_contribution,
)


User = get_user_model()


@override_settings(

    # Faster password hashing exclusively for automated tests.
    # Never use this password hasher in production.
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher"
    ],

    # Isolate test rate-limit counters from other environments.
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "amphibia-tests",
        }
    },
)
class EncyclopediaTests(TestCase):

    def setUp(self):
        """
        Create fresh test accounts and example scientific data.
        """

        # Prevent counters from previous tests affecting results.
        cache.clear()

        # Create an ordinary contributor.
        self.author = User.objects.create_user(
            username="contributor",
            password="TestingPassword123!",
        )

        # Create a separate scientific reviewer.
        self.reviewer = User.objects.create_user(
            username="reviewer",
            password="TestingPassword456!",
        )

        # Create another ordinary account for access-control tests.
        self.visitor = User.objects.create_user(
            username="ordinary_user",
            password="TestingPassword789!",
        )

        # Retrieve the specific scientific review permission.
        self.review_permission = Permission.objects.get(
            codename="verify_revision",
            content_type__app_label="encyclopedia",
            content_type__model="revision",
        )

        # Only the reviewer receives the permission.
        self.reviewer.user_permissions.add(
            self.review_permission
        )

        # Use synthetic species data.
        self.species = Species.objects.create(
            common_name="Example Frog",
            scientific_name="Example species",
            slug="example-frog",
            family="Example family",
            genus="Example",
        )

        # Default valid scientific contribution.
        self.data = {
            "category": Category.HABITAT,
            "text": "Example scientific contribution.",
            "source_title": "Example scientific reference",
            "source_url": "https://example.com/reference",
            "extra_sources": [],
        }

    def publish_example(self):
        """
        Reusable helper for publishing a valid contribution.
        """

        return publish_contribution(
            user=self.author,
            species=self.species,
            data=self.data.copy(),
        )

    def verify_example(self, revision):
        """
        Reusable helper for independently verifying a revision.
        """

        return review_contribution(
            user=self.reviewer,
            revision=revision,
            decision=ReviewDecision.VERIFIED,
            notes="Example evidence checked.",
        )

    # 
    # Publication tests
    # 

    def test_valid_publication(self):
        """Valid contributions must be stored."""

        revision = self.publish_example()

        self.assertEqual(revision.number, 1)

        self.assertEqual(
            Contribution.objects.count(),
            1,
        )

        self.assertEqual(
            Revision.objects.count(),
            1,
        )

    def test_missing_source(self):
        """Reject contributions without a primary source."""

        data = self.data.copy()

        data["source_url"] = ""

        with self.assertRaises(ValidationError):

            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

        # Confirm that the failed transaction was rolled back.
        self.assertEqual(
            Contribution.objects.count(),
            0,
        )

        self.assertEqual(
            Revision.objects.count(),
            0,
        )

    def test_new_contribution_is_unreviewed(self):
        """New contributions must never be automatically verified."""

        revision = self.publish_example()

        self.assertEqual(
            revision.status,
            "unreviewed",
        )

    def test_valid_http_submission(self):
        """A valid browser submission must publish a contribution."""

        self.client.force_login(self.author)

        data = self.data.copy()

        data["extra_sources"] = ""

        response = self.client.post(

            reverse(
                "encyclopedia:contribute",
                args=[self.species.slug],
            ),

            data,
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            Contribution.objects.count(),
            1,
        )

    # 
    # Unsafe input tests
    # 

    def test_javascript_source_rejected(self):
        """Reject executable JavaScript URLs."""

        data = self.data.copy()

        data["source_url"] = "javascript:alert(1)"

        with self.assertRaises(ValidationError):

            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

        self.assertEqual(
            Revision.objects.count(),
            0,
        )

    def test_invalid_additional_reference(self):
        """Every additional reference must also be valid."""

        data = self.data.copy()

        data["extra_sources"] = [
            "not-a-valid-url"
        ]

        with self.assertRaises(ValidationError):

            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

    def test_embedded_credentials_rejected(self):
        """Reject reference URLs containing embedded credentials."""

        data = self.data.copy()

        data["source_url"] = (
            "https://username:password@example.com/"
        )

        with self.assertRaises(ValidationError):

            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

    def test_xss_content_is_escaped(self):
        """
        Verify that submitted HTML is rendered as text,
        rather than executable browser code.
        """

        data = self.data.copy()

        data["text"] = "<script>alert(1)</script>"

        publish_contribution(
            user=self.author,
            species=self.species,
            data=data,
        )

        response = self.client.get(

            reverse(
                "encyclopedia:species",
                args=[self.species.slug],
            )
        )

        # Executable HTML must not appear in the response.
        self.assertNotContains(
            response,
            "<script>alert(1)</script>",
        )

        # The harmless escaped representation should remain.
        self.assertContains(
            response,
            "&lt;script&gt;alert(1)&lt;/script&gt;",
        )

    # 
    # Authentication and authorisation tests
    # 

    def test_anonymous_publication_blocked(self):
        """Anonymous visitors must not publish facts."""

        response = self.client.post(

            reverse(
                "encyclopedia:contribute",
                args=[self.species.slug],
            ),

            self.data,
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            Contribution.objects.count(),
            0,
        )

    def test_registration_privilege_escalation(self):
        """
        Attempt to register an administrative account by
        including unauthorised fields in the HTTP request.
        """

        response = self.client.post(

            reverse("encyclopedia:register"),

            {
                "username": "new_contributor",
                "password1": "UniqueTestingPassword123!",
                "password2": "UniqueTestingPassword123!",

                # These unauthorised fields must be ignored.
                "is_staff": "True",
                "is_superuser": "True",

                "user_permissions": [
                    self.review_permission.pk
                ],
            },
        )

        self.assertEqual(response.status_code, 302)

        user = User.objects.get(
            username="new_contributor"
        )

        self.assertFalse(user.is_staff)

        self.assertFalse(user.is_superuser)

        self.assertFalse(
            user.has_perm("encyclopedia.verify_revision")
        )

    def test_unauthorised_edit(self):
        """An ordinary account cannot edit another author's fact."""

        revision = self.publish_example()

        self.client.force_login(self.visitor)

        response = self.client.post(

            reverse(
                "encyclopedia:edit",
                args=[revision.contribution_id],
            ),

            self.data,
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            Revision.objects.count(),
            1,
        )

    def test_unauthorised_service_edit(self):
        """The service layer must independently enforce ownership."""

        revision = self.publish_example()

        with self.assertRaises(PermissionDenied):

            revise_contribution(
                user=self.visitor,
                contribution=revision.contribution,
                expected_number=1,
                data=self.data,
            )

    def test_unauthorised_review(self):
        """Ordinary contributors cannot verify scientific facts."""

        revision = self.publish_example()

        with self.assertRaises(PermissionDenied):

            review_contribution(
                user=self.visitor,
                revision=revision,
                decision=ReviewDecision.VERIFIED,
                notes="Unauthorised approval.",
            )

        self.assertEqual(
            Review.objects.count(),
            0,
        )

    def test_unauthorised_review_http_request(self):
        """Direct requests cannot bypass reviewer permissions."""

        revision = self.publish_example()

        self.client.force_login(self.visitor)

        response = self.client.post(

            reverse(
                "encyclopedia:review",
                args=[revision.pk],
            ),

            {
                "decision": "verified",
                "notes": "Unauthorised approval.",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            Review.objects.count(),
            0,
        )

    def test_self_review_prohibited(self):
        """Trusted reviewers cannot approve their own work."""

        # Temporarily grant the author reviewer permissions.
        self.author.user_permissions.add(
            self.review_permission
        )

        revision = self.publish_example()

        with self.assertRaises(PermissionDenied):

            review_contribution(
                user=self.author,
                revision=revision,
                decision=ReviewDecision.VERIFIED,
                notes="Self-review attempt.",
            )

    # 
    # Verification and revision tests
    # 

    def test_authorised_verification(self):
        """Trusted independent reviewers can verify claims."""

        revision = self.publish_example()

        self.verify_example(revision)

        revision.refresh_from_db()

        self.assertEqual(
            revision.status,
            "verified",
        )

    def test_invalid_review_decision(self):
        """Reject verification decisions outside the defined choices."""

        revision = self.publish_example()

        with self.assertRaises(ValidationError):

            review_contribution(
                user=self.reviewer,
                revision=revision,
                decision="super_verified",
                notes="Invalid decision.",
            )

    def test_edit_resets_verification(self):
        """Modifying a verified contribution requires a new review."""

        original = self.publish_example()

        self.verify_example(original)

        data = self.data.copy()

        data["text"] = "Updated scientific contribution."

        updated = revise_contribution(
            user=self.author,
            contribution=original.contribution,
            expected_number=1,
            data=data,
        )

        self.assertEqual(updated.number, 2)

        self.assertEqual(
            updated.status,
            "unreviewed",
        )

        original.refresh_from_db()

        # Previous verification and factual content remain intact.
        self.assertEqual(
            original.status,
            "verified",
        )

        self.assertEqual(
            original.text,
            self.data["text"],
        )

    def test_duplicate_review(self):
        """An existing review cannot be overwritten."""

        revision = self.publish_example()

        self.verify_example(revision)

        with self.assertRaises(ValidationError):

            self.verify_example(revision)

        self.assertEqual(
            Review.objects.count(),
            1,
        )

    def test_outdated_revision_cannot_be_reviewed(self):
        """A superseded revision cannot receive a new review."""

        original = self.publish_example()

        revise_contribution(
            user=self.author,
            contribution=original.contribution,
            expected_number=1,
            data=self.data,
        )

        with self.assertRaises(ValidationError):

            self.verify_example(original)

    def test_stale_edit_rejected(self):
        """An outdated editing form must not overwrite newer work."""

        original = self.publish_example()

        revise_contribution(
            user=self.author,
            contribution=original.contribution,
            expected_number=1,
            data=self.data,
        )

        with self.assertRaises(ValidationError):

            revise_contribution(
                user=self.author,
                contribution=original.contribution,
                expected_number=1,
                data=self.data,
            )

    def test_rejected_content_hidden(self):
        """
        Rejected content must be hidden from public species pages
        and the public revision history.
        """

        revision = self.publish_example()

        review_contribution(
            user=self.reviewer,
            revision=revision,
            decision=ReviewDecision.REJECTED,
            notes="Evidence does not support the claim.",
        )

        species_response = self.client.get(

            reverse(
                "encyclopedia:species",
                args=[self.species.slug],
            )
        )

        self.assertNotContains(
            species_response,
            self.data["text"],
        )

        history_response = self.client.get(

            reverse(
                "encyclopedia:history",
                args=[revision.contribution_id],
            )
        )

        self.assertNotContains(
            history_response,
            self.data["text"],
        )

        # The original revision remains in the database.
        self.assertTrue(

            Revision.objects.filter(
                pk=revision.pk
            ).exists()
        )

        # The original author retains access.
        self.client.force_login(self.author)

        author_response = self.client.get(

            reverse(
                "encyclopedia:history",
                args=[revision.contribution_id],
            )
        )

        self.assertContains(
            author_response,
            self.data["text"],
        )

    # 
    # HTTP and browser security tests
    # 

    def test_csrf_protection(self):
        """Reject state-changing requests without CSRF tokens."""

        # Django's normal test client bypasses CSRF validation.
        # Explicitly enable it for this test.
        secure_client = Client(
            enforce_csrf_checks=True
        )

        secure_client.force_login(self.author)

        response = secure_client.post(

            reverse(
                "encyclopedia:contribute",
                args=[self.species.slug],
            ),

            self.data,
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            Contribution.objects.count(),
            0,
        )

    def test_logout_requires_post(self):
        """Logging out through a GET request must be prohibited."""

        self.client.force_login(self.author)

        response = self.client.get(
            reverse("logout")
        )

        self.assertEqual(response.status_code, 405)

    def test_content_security_policy(self):
        """Public pages must contain the restrictive CSP header."""

        response = self.client.get(
            reverse("encyclopedia:home")
        )

        self.assertIn(
            "script-src 'none'",
            response["Content-Security-Policy"],
        )

        self.assertIn(
            "frame-ancestors 'none'",
            response["Content-Security-Policy"],
        )

    def test_login_rate_limit(self):
        """Repeated authentication requests must be throttled."""

        # Freeze time so requests cannot cross a rate-limit window.
        with patch(
            "encyclopedia.middleware.time.time",
            return_value=1800000001,
        ):

            for _ in range(10):

                response = self.client.post(

                    reverse("login"),

                    {
                        "username": "nonexistent_user",
                        "password": "incorrect-password",
                    },
                )

                self.assertEqual(
                    response.status_code,
                    200,
                )

            # The eleventh request exceeds the configured limit.
            response = self.client.post(

                reverse("login"),

                {
                    "username": "nonexistent_user",
                    "password": "incorrect-password",
                },
            )

        self.assertEqual(response.status_code, 429)

        self.assertIn(
            "Retry-After",
            response.headers,
        )

    # 
    # Public encyclopedia tests
    # 

    def test_public_species_access(self):
        """Visitors can read the encyclopedia without registering."""

        self.publish_example()

        response = self.client.get(

            reverse(
                "encyclopedia:species",
                args=[self.species.slug],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "Not reviewed",
        )

    def test_species_search(self):
        """The species directory must support name searches."""

        response = self.client.get(

            reverse("encyclopedia:home"),

            {
                "q": "Example Frog"
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.species.common_name,
        )