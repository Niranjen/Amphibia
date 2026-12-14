"""
Automated tests for Amphibia.

Tests community species publication, scientific contributions,
collaborative editing, independent verification, authentication,
authorisation, database integrity and browser security.
"""

import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Permission
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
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
    publish_species,
    publish_contribution,
    revise_contribution,
    review_contribution,
)


User = get_user_model()


@override_settings(
    # Faster password hashing is used exclusively during testing.
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher"
    ],

    # Isolate testing cache counters from other environments.
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "amphibia-tests",
        }
    },

    # Collaborative editing is enabled individually where required.
    AMPHIBIA_COLLABORATIVE_EDITING=False,

    # Permit HTTP requests from the development test client.
    SECURE_SSL_REDIRECT=False,
)
class EncyclopediaTests(TestCase):
    """Functional and security tests for Amphibia."""

    def setUp(self):
        """Create fresh accounts and scientific test data."""

        cache.clear()

        self.author = User.objects.create_user(
            username="contributor",
            password="TestingPassword123!",
        )

        self.reviewer = User.objects.create_user(
            username="reviewer",
            password="TestingPassword456!",
        )

        self.visitor = User.objects.create_user(
            username="ordinary_user",
            password="TestingPassword789!",
        )

        # Retrieve the scientific review permission.
        self.review_permission = Permission.objects.get(
            codename="verify_revision",
            content_type__app_label="encyclopedia",
            content_type__model="revision",
        )

        self.reviewer.user_permissions.add(
            self.review_permission
        )

        # All species information used here is synthetic.
        self.species = Species.objects.create(
            common_name="Example Frog",
            scientific_name="Example species",
            slug="example-frog",
            family="Exampleidae",
            genus="Example",
            created_by=self.author,
        )

        self.data = {
            "category": Category.HABITAT,
            "text": "Example scientific contribution.",
            "source_title": "Example scientific reference",
            "source_url": "https://example.com/reference",
            "extra_sources": [],
        }

        self.species_data = {
            "common_name": "Synthetic Frog",
            "scientific_name": "Testus frogus",
            "family": "Testidae",
            "genus": "Testus",
            "category": Category.TAXONOMY,
            "text": "Synthetic species description.",
            "source_title": "Example taxonomy reference",
            "source_url": "https://example.com/taxonomy",
            "extra_sources": [],
        }

    # Reusable testing helpers

    def publish_example(self):
        """Publish a valid scientific contribution."""

        return publish_contribution(
            user=self.author,
            species=self.species,
            data=self.data.copy(),
        )

    def publish_example_species(self):
        """Publish a valid community-created species."""

        return publish_species(
            user=self.author,
            data=self.species_data.copy(),
        )

    def verify_example(self, revision):
        """Independently verify a revision."""

        return review_contribution(
            user=self.reviewer,
            revision=revision,
            decision=ReviewDecision.VERIFIED,
            notes="Example evidence checked.",
        )

    def reject_example(self, revision):
        """Record a rejected scientific revision."""

        return review_contribution(
            user=self.reviewer,
            revision=revision,
            decision=ReviewDecision.REJECTED,
            notes="The evidence does not support the claim.",
        )

    def updated_data(self):
        """Return genuinely modified scientific content."""

        return {
            **self.data,
            "text": "Updated scientific contribution.",
        }

    def browser_data(self, data):
        """Convert service data into browser form data."""

        result = data.copy()

        if isinstance(result.get("extra_sources"), list):
            result["extra_sources"] = "\n".join(
                result["extra_sources"]
            )

        return result

    def edit_url(self, revision):
        """Return the editing URL for a contribution."""

        return reverse(
            "encyclopedia:edit",
            args=[revision.contribution_id],
        )

    def history_url(self, revision):
        """Return the revision history URL."""

        return reverse(
            "encyclopedia:history",
            args=[revision.contribution_id],
        )

    def species_url(self, species=None):
        """Return the public species article URL."""

        species = species or self.species

        return reverse(
            "encyclopedia:species",
            args=[species.slug],
        )

    def contribution_url(self):
        """Return the scientific contribution publication URL."""

        return reverse(
            "encyclopedia:contribute",
            args=[self.species.slug],
        )

    def submit_revision(self, revision, user=None, data=None):
        """Create a modified revision using the service layer."""

        return revise_contribution(
            user=user if user is not None else self.author,
            contribution=revision.contribution,
            expected_number=revision.number,
            data=data if data is not None else self.updated_data(),
        )

    # Community species publication tests

    def test_ordinary_user_can_create_species(self):
        """Species creation does not require administrator privileges."""

        self.assertFalse(self.author.is_staff)
        self.assertFalse(self.author.is_superuser)

        species = self.publish_example_species()

        self.assertEqual(
            species.scientific_name,
            "Testus frogus",
        )

        self.assertEqual(species.created_by, self.author)

    def test_species_creation_records_initial_taxonomy(self):
        """Species creation must include a sourced taxonomy contribution."""

        species = self.publish_example_species()

        contribution = Contribution.objects.get(
            species=species,
            is_initial_taxonomy=True,
        )

        revision = contribution.revisions.get(number=1)

        self.assertEqual(contribution.author, self.author)
        self.assertEqual(revision.author, self.author)
        self.assertEqual(revision.category, Category.TAXONOMY)

        self.assertEqual(
            revision.source_url,
            self.species_data["source_url"],
        )

        self.assertIn(species.scientific_name, revision.text)
        self.assertIn(species.family, revision.text)

    def test_new_species_is_unreviewed(self):
        """New species must not automatically receive verification."""

        species = self.publish_example_species()

        revision = Revision.objects.get(
            contribution__species=species
        )

        self.assertEqual(revision.status, "unreviewed")
        self.assertFalse(revision.is_verified)
        self.assertEqual(Review.objects.count(), 0)

    def test_species_creation_without_reference(self):
        """Species publication requires a supporting reference."""

        data = {
            **self.species_data,
            "source_url": "",
        }

        with self.assertRaises(ValidationError):
            publish_species(user=self.author, data=data)

        self.assertFalse(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).exists()
        )

        self.assertEqual(Contribution.objects.count(), 0)

    def test_species_publication_transaction_rollback(self):
        """A failed initial revision must roll back species creation."""

        with patch(
            "encyclopedia.services._create_revision",
            side_effect=ValidationError(
                "Simulated revision failure."
            ),
        ):
            with self.assertRaises(ValidationError):
                self.publish_example_species()

        self.assertFalse(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).exists()
        )

        self.assertEqual(Contribution.objects.count(), 0)
        self.assertEqual(Revision.objects.count(), 0)

    def test_duplicate_species_rejected(self):
        """Prevent duplicate species articles."""

        self.publish_example_species()

        with self.assertRaises(ValidationError):
            self.publish_example_species()

        self.assertEqual(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).count(),
            1,
        )

    def test_case_insensitive_duplicate_species(self):
        """Capitalisation must not bypass duplicate detection."""

        self.publish_example_species()

        data = {
            **self.species_data,
            "scientific_name": "TESTUS FROGUS",
        }

        with self.assertRaises(ValidationError):
            publish_species(user=self.visitor, data=data)

        self.assertEqual(
            Species.objects.filter(
                scientific_name__iexact="Testus frogus"
            ).count(),
            1,
        )

    def test_database_prevents_duplicate_species(self):
        """Database constraints independently prevent duplicates."""

        self.publish_example_species()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Species.objects.create(
                    common_name="Duplicate Frog",
                    scientific_name="TESTUS FROGUS",
                    slug="duplicate-test-frog",
                    family="Testidae",
                    genus="Testus",
                )

    def test_invalid_species_genus(self):
        """The genus must match the scientific name."""

        data = {
            **self.species_data,
            "genus": "Incorrectgenus",
        }

        with self.assertRaises(ValidationError):
            publish_species(user=self.author, data=data)

    def test_invalid_scientific_name(self):
        """Reject incorrectly formatted scientific names."""

        invalid_names = [
            "Testus",
            "Testus frogus extra",
            "Testus 123",
            "<script>alert(1)</script>",
        ]

        for name in invalid_names:
            with self.subTest(name=name):

                data = {
                    **self.species_data,
                    "scientific_name": name,
                }

                with self.assertRaises(ValidationError):
                    publish_species(
                        user=self.author,
                        data=data,
                    )

    def test_scientific_name_normalisation(self):
        """Normalise scientific names before publication."""

        data = {
            **self.species_data,
            "scientific_name": "  TESTUS   FROGUS  ",
        }

        species = publish_species(
            user=self.author,
            data=data,
        )

        self.assertEqual(
            species.scientific_name,
            "Testus frogus",
        )

        self.assertEqual(species.slug, "testus-frogus")

    def test_species_creation_http_request(self):
        """Registered users can create species through the website."""

        self.client.force_login(self.author)

        response = self.client.post(
            reverse("encyclopedia:add_species"),
            self.browser_data(self.species_data),
        )

        species = Species.objects.get(
            scientific_name="Testus frogus"
        )

        self.assertRedirects(
            response,
            self.species_url(species),
        )

        self.assertEqual(species.created_by, self.author)

    def test_species_form_requires_reference(self):
        """Reject browser submissions without references."""

        self.client.force_login(self.author)

        data = self.browser_data(self.species_data)
        data["source_url"] = ""

        response = self.client.post(
            reverse("encyclopedia:add_species"),
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)

        self.assertFalse(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).exists()
        )

    def test_anonymous_species_creation_blocked(self):
        """Anonymous visitors cannot create species articles."""

        response = self.client.post(
            reverse("encyclopedia:add_species"),
            self.browser_data(self.species_data),
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).exists()
        )

    def test_anonymous_species_service_blocked(self):
        """The service must independently enforce authentication."""

        with self.assertRaises(PermissionDenied):
            publish_species(
                user=AnonymousUser(),
                data=self.species_data,
            )

    def test_inactive_account_cannot_publish_species(self):
        """Disabled contributor accounts cannot publish species."""

        self.author.is_active = False
        self.author.save(update_fields=["is_active"])

        with self.assertRaises(PermissionDenied):
            self.publish_example_species()

    def test_species_creator_cannot_be_impersonated(self):
        """Ignore unauthorised creator and verification attributes."""

        data = {
            **self.species_data,
            "created_by": self.reviewer.pk,
            "author": self.reviewer.pk,
            "is_verified": True,
        }

        species = publish_species(
            user=self.author,
            data=data,
        )

        revision = Revision.objects.get(
            contribution__species=species
        )

        self.assertEqual(species.created_by, self.author)
        self.assertEqual(revision.author, self.author)
        self.assertEqual(revision.status, "unreviewed")

    # Scientific contribution tests

    def test_valid_publication(self):
        """Valid scientific contributions must be stored."""

        revision = self.publish_example()

        self.assertEqual(revision.number, 1)
        self.assertEqual(Contribution.objects.count(), 1)
        self.assertEqual(Revision.objects.count(), 1)
        self.assertEqual(revision.author, self.author)
        self.assertEqual(revision.contribution.author, self.author)

    def test_missing_source(self):
        """Reject contributions without primary references."""

        data = {
            **self.data,
            "source_url": "",
        }

        with self.assertRaises(ValidationError):
            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

        self.assertEqual(Contribution.objects.count(), 0)
        self.assertEqual(Revision.objects.count(), 0)

    def test_empty_scientific_statement(self):
        """Reject whitespace-only scientific contributions."""

        data = {
            **self.data,
            "text": "   ",
        }

        with self.assertRaises(ValidationError):
            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

    def test_invalid_contribution_category(self):
        """Reject categories outside the permitted choices."""

        data = {
            **self.data,
            "category": "invalid_category",
        }

        with self.assertRaises(ValidationError):
            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

    def test_new_contribution_is_unreviewed(self):
        """New contributions must not inherit verification."""

        revision = self.publish_example()

        self.assertEqual(revision.status, "unreviewed")
        self.assertFalse(revision.is_verified)

    def test_valid_http_submission(self):
        """Publish a valid scientific contribution through the website."""

        self.client.force_login(self.author)

        response = self.client.post(
            self.contribution_url(),
            self.browser_data(self.data),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Contribution.objects.count(), 1)

    def test_duplicate_references_removed(self):
        """Repeated supporting references must be removed."""

        data = {
            **self.data,
            "extra_sources": [
                "https://example.com/reference",
                "https://example.com/second",
                "https://example.com/second",
            ],
        }

        revision = publish_contribution(
            user=self.author,
            species=self.species,
            data=data,
        )

        self.assertEqual(
            revision.extra_sources,
            ["https://example.com/second"],
        )

    def test_ordinary_contribution_not_initial_taxonomy(self):
        """Contributors cannot assign protected taxonomy flags."""

        data = {
            **self.data,
            "is_initial_taxonomy": True,
        }

        revision = publish_contribution(
            user=self.author,
            species=self.species,
            data=data,
        )

        self.assertFalse(
            revision.contribution.is_initial_taxonomy
        )

    def test_initial_taxonomy_category_cannot_change(self):
        """Initial taxonomy contributions must remain taxonomy."""

        species = self.publish_example_species()

        contribution = Contribution.objects.get(
            species=species,
            is_initial_taxonomy=True,
        )

        with self.assertRaises(ValidationError):
            revise_contribution(
                user=self.author,
                contribution=contribution,
                expected_number=1,
                data=self.updated_data(),
            )

        self.assertEqual(contribution.revisions.count(), 1)

    # Malicious input tests

    def test_javascript_source_rejected(self):
        """Reject executable JavaScript reference URLs."""

        data = {
            **self.data,
            "source_url": "javascript:alert(1)",
        }

        with self.assertRaises(ValidationError):
            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

        self.assertEqual(Revision.objects.count(), 0)

    def test_invalid_additional_reference(self):
        """All additional reference URLs must be valid."""

        data = {
            **self.data,
            "extra_sources": ["not-a-valid-url"],
        }

        with self.assertRaises(ValidationError):
            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

    def test_embedded_credentials_rejected(self):
        """Reject reference URLs containing credentials."""

        data = {
            **self.data,
            "source_url": (
                "https://username:password@example.com/"
            ),
        }

        with self.assertRaises(ValidationError):
            publish_contribution(
                user=self.author,
                species=self.species,
                data=data,
            )

    def test_unsupported_url_schemes_rejected(self):
        """Reference URLs must use HTTP or HTTPS."""

        invalid_urls = [
            "file:///etc/passwd",
            "ftp://example.com/reference",
            "data:text/html,example",
        ]

        for url in invalid_urls:
            with self.subTest(url=url):

                data = {
                    **self.data,
                    "source_url": url,
                }

                with self.assertRaises(ValidationError):
                    publish_contribution(
                        user=self.author,
                        species=self.species,
                        data=data,
                    )

    def test_xss_content_is_escaped(self):
        """User-submitted HTML must render as harmless text."""

        data = {
            **self.data,
            "text": "<script>alert(1)</script>",
        }

        publish_contribution(
            user=self.author,
            species=self.species,
            data=data,
        )

        response = self.client.get(self.species_url())

        self.assertNotContains(
            response,
            "<script>alert(1)</script>",
        )

        self.assertContains(
            response,
            "&lt;script&gt;alert(1)&lt;/script&gt;",
        )

    # Authentication and authorisation tests

    def test_anonymous_publication_blocked(self):
        """Anonymous visitors cannot publish scientific facts."""

        response = self.client.post(
            self.contribution_url(),
            self.browser_data(self.data),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Contribution.objects.count(), 0)

    def test_registration_privilege_escalation(self):
        """Registration must not assign administrative privileges."""

        response = self.client.post(
            reverse("encyclopedia:register"),
            {
                "username": "new_contributor",
                "password1": "UniqueTestingPassword123!",
                "password2": "UniqueTestingPassword123!",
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
        """Ownership restrictions apply when collaboration is disabled."""

        revision = self.publish_example()

        self.client.force_login(self.visitor)

        data = self.browser_data(self.updated_data())
        data["expected_number"] = 1

        response = self.client.post(
            self.edit_url(revision),
            data,
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Revision.objects.count(), 1)

    def test_unauthorised_service_edit(self):
        """The service independently enforces editing permissions."""

        revision = self.publish_example()

        with self.assertRaises(PermissionDenied):
            self.submit_revision(
                revision,
                user=self.visitor,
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

        self.assertEqual(Review.objects.count(), 0)

    def test_unauthorised_review_http_request(self):
        """Direct HTTP requests cannot bypass reviewer permissions."""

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
        self.assertEqual(Review.objects.count(), 0)

    def test_self_review_prohibited(self):
        """Reviewers cannot independently verify their own work."""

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

    # Collaborative editing tests

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_collaborative_editing(self):
        """Registered users can edit another user's contribution."""

        original = self.publish_example()

        updated = self.submit_revision(
            original,
            user=self.visitor,
        )

        self.assertEqual(updated.number, 2)
        self.assertEqual(updated.author, self.visitor)
        self.assertEqual(updated.contribution.author, self.author)

        self.assertEqual(
            original.contribution.revisions.count(),
            2,
        )

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_collaborative_http_edit(self):
        """Collaborative editing must work through the website."""

        original = self.publish_example()

        self.client.force_login(self.visitor)

        data = self.browser_data(self.updated_data())
        data["expected_number"] = 1

        response = self.client.post(
            self.edit_url(original),
            data,
        )

        self.assertEqual(response.status_code, 302)

        updated = original.contribution.revisions.latest(
            "number"
        )

        self.assertEqual(updated.author, self.visitor)
        self.assertEqual(updated.number, 2)

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_collaborative_edit_preserves_original(self):
        """Collaborative edits must preserve historical content."""

        original = self.publish_example()

        self.submit_revision(
            original,
            user=self.visitor,
        )

        original.refresh_from_db()

        self.assertEqual(original.text, self.data["text"])
        self.assertEqual(original.author, self.author)

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_collaborative_edit_resets_verification(self):
        """Collaborative revisions must initially be unreviewed."""

        original = self.publish_example()

        self.verify_example(original)

        updated = self.submit_revision(
            original,
            user=self.visitor,
        )

        original.refresh_from_db()

        self.assertTrue(original.is_verified)
        self.assertFalse(updated.is_verified)
        self.assertEqual(updated.status, "unreviewed")

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_reviewer_cannot_verify_own_revision(self):
        """Reviewers cannot approve revisions they personally edited."""

        original = self.publish_example()

        updated = self.submit_revision(
            original,
            user=self.reviewer,
        )

        with self.assertRaises(PermissionDenied):
            review_contribution(
                user=self.reviewer,
                revision=updated,
                decision=ReviewDecision.VERIFIED,
                notes="Self-verification attempt.",
            )

        self.assertEqual(Review.objects.count(), 0)

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_original_author_cannot_verify_collaborative_revision(self):
        """Original contributors cannot independently review their facts."""

        self.author.user_permissions.add(
            self.review_permission
        )

        original = self.publish_example()

        updated = self.submit_revision(
            original,
            user=self.visitor,
        )

        with self.assertRaises(PermissionDenied):
            review_contribution(
                user=self.author,
                revision=updated,
                decision=ReviewDecision.VERIFIED,
                notes="Original contributor approval.",
            )

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_inactive_user_cannot_edit(self):
        """Disabled accounts cannot edit scientific contributions."""

        revision = self.publish_example()

        self.visitor.is_active = False
        self.visitor.save(update_fields=["is_active"])

        with self.assertRaises(PermissionDenied):
            self.submit_revision(
                revision,
                user=self.visitor,
            )

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_rejected_content_cannot_be_edited_by_unrelated_user(self):
        """Collaborative editing cannot bypass moderation restrictions."""

        revision = self.publish_example()

        self.reject_example(revision)

        with self.assertRaises(PermissionDenied):
            self.submit_revision(
                revision,
                user=self.visitor,
            )

    @override_settings(AMPHIBIA_COLLABORATIVE_EDITING=True)
    def test_rejected_content_edit_interface_protected(self):
        """Rejected content must not leak through editing forms."""

        revision = self.publish_example()

        self.reject_example(revision)

        self.client.force_login(self.visitor)

        response = self.client.get(
            self.edit_url(revision)
        )

        self.assertEqual(response.status_code, 403)

    # Scientific verification and revision integrity tests

    def test_authorised_verification(self):
        """Independent trusted reviewers can verify contributions."""

        revision = self.publish_example()

        self.verify_example(revision)

        revision.refresh_from_db()

        self.assertEqual(
            revision.status,
            ReviewDecision.VERIFIED,
        )

        self.assertTrue(revision.is_verified)

    def test_invalid_review_decision(self):
        """Reject review decisions outside the permitted choices."""

        revision = self.publish_example()

        with self.assertRaises(ValidationError):
            review_contribution(
                user=self.reviewer,
                revision=revision,
                decision="super_verified",
                notes="Invalid decision.",
            )

    def test_empty_review_notes(self):
        """Scientific reviewers must provide a justification."""

        revision = self.publish_example()

        with self.assertRaises(ValidationError):
            review_contribution(
                user=self.reviewer,
                revision=revision,
                decision=ReviewDecision.VERIFIED,
                notes="   ",
            )

    def test_edit_resets_verification(self):
        """Modifying a verified contribution requires a new review."""

        original = self.publish_example()

        self.verify_example(original)

        updated = self.submit_revision(original)

        self.assertEqual(updated.number, 2)
        self.assertEqual(updated.status, "unreviewed")

        original.refresh_from_db()

        self.assertEqual(
            original.status,
            ReviewDecision.VERIFIED,
        )

        self.assertEqual(
            original.text,
            self.data["text"],
        )

    def test_duplicate_review(self):
        """Existing scientific reviews cannot be overwritten."""

        revision = self.publish_example()

        self.verify_example(revision)

        with self.assertRaises(ValidationError):
            self.verify_example(revision)

        self.assertEqual(Review.objects.count(), 1)

    def test_outdated_revision_cannot_be_reviewed(self):
        """A superseded revision cannot receive a new review."""

        original = self.publish_example()

        # Create genuinely changed content.
        # Identical submissions are rejected by the service.
        updated = revise_contribution(
            user=self.author,
            contribution=original.contribution,
            expected_number=1,
            data=self.updated_data(),
        )

        self.assertEqual(updated.number, 2)

        # Attempt to review the superseded first revision.
        with self.assertRaisesMessage(
            ValidationError,
            "This revision is no longer current.",
        ):
            self.verify_example(original)

        self.assertEqual(Review.objects.count(), 0)

    def test_stale_edit_rejected(self):
        """Outdated editing forms cannot overwrite newer revisions."""

        original = self.publish_example()

        # Create revision two using modified content.
        updated = revise_contribution(
            user=self.author,
            contribution=original.contribution,
            expected_number=1,
            data=self.updated_data(),
        )

        self.assertEqual(updated.number, 2)

        # Simulate a different submission using an outdated form.
        stale_data = {
            **self.data,
            "text": "Conflicting older submission.",
        }

        with self.assertRaisesMessage(
            ValidationError,
            "This contribution has changed.",
        ):
            revise_contribution(
                user=self.author,
                contribution=original.contribution,
                expected_number=1,
                data=stale_data,
            )

        # Confirm that no third revision was created.
        self.assertEqual(
            original.contribution.revisions.count(),
            2,
        )

    def test_unchanged_revision_rejected(self):
        """Identical submissions cannot create unnecessary revisions."""

        original = self.publish_example()

        with self.assertRaisesMessage(
            ValidationError,
            "No changes were detected in this contribution.",
        ):
            revise_contribution(
                user=self.author,
                contribution=original.contribution,
                expected_number=1,
                data=self.data.copy(),
            )

        self.assertEqual(
            original.contribution.revisions.count(),
            1,
        )

    def test_rejected_content_hidden(self):
        """Rejected scientific information is hidden publicly."""

        revision = self.publish_example()

        self.reject_example(revision)

        species_response = self.client.get(
            self.species_url()
        )

        self.assertNotContains(
            species_response,
            self.data["text"],
        )

        history_response = self.client.get(
            self.history_url(revision)
        )

        self.assertNotContains(
            history_response,
            self.data["text"],
        )

        # Rejected revisions remain stored for accountability.
        self.assertTrue(
            Revision.objects.filter(
                pk=revision.pk
            ).exists()
        )

    def test_author_can_view_rejected_content(self):
        """Original contributors retain access to rejected work."""

        revision = self.publish_example()

        self.reject_example(revision)

        self.client.force_login(self.author)

        response = self.client.get(
            self.history_url(revision)
        )

        self.assertContains(
            response,
            self.data["text"],
        )

    def test_author_can_correct_rejected_content(self):
        """Original contributors can submit corrected revisions."""

        original = self.publish_example()

        self.reject_example(original)

        updated = self.submit_revision(original)

        original.refresh_from_db()

        self.assertEqual(
            original.status,
            ReviewDecision.REJECTED,
        )

        self.assertEqual(updated.status, "unreviewed")

    def test_legacy_revision_author_fallback(self):
        """Historical revisions preserve original-author attribution."""

        revision = self.publish_example()

        # Simulate a revision created before individual authorship.
        Revision.objects.filter(
            pk=revision.pk
        ).update(author=None)

        revision.refresh_from_db()

        self.assertEqual(
            revision.effective_author,
            self.author,
        )

        self.assertEqual(
            revision.effective_author_id,
            self.author.pk,
        )

    # HTTP and browser security tests

    def test_csrf_protection(self):
        """Reject contribution submissions without CSRF tokens."""

        secure_client = Client(
            enforce_csrf_checks=True
        )

        secure_client.force_login(self.author)

        response = secure_client.post(
            self.contribution_url(),
            self.browser_data(self.data),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Contribution.objects.count(), 0)

    def test_species_creation_csrf_protection(self):
        """Species creation must require valid CSRF tokens."""

        secure_client = Client(
            enforce_csrf_checks=True
        )

        secure_client.force_login(self.author)

        response = secure_client.post(
            reverse("encyclopedia:add_species"),
            self.browser_data(self.species_data),
        )

        self.assertEqual(response.status_code, 403)

        self.assertFalse(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).exists()
        )

    def test_logout_requires_post(self):
        """Logging out using GET requests must be prohibited."""

        self.client.force_login(self.author)

        response = self.client.get(
            reverse("logout")
        )

        self.assertEqual(response.status_code, 405)

    def test_content_security_policy(self):
        """Public pages must contain restrictive security headers."""

        response = self.client.get(
            reverse("encyclopedia:home")
        )

        policy = response["Content-Security-Policy"]

        self.assertIn("script-src 'none'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("object-src 'none'", policy)

        self.assertEqual(
            response["X-Content-Type-Options"],
            "nosniff",
        )

        self.assertEqual(
            response["X-Frame-Options"],
            "DENY",
        )

    def test_authenticated_response_not_cached(self):
        """Authenticated responses must not be publicly cached."""

        self.client.force_login(self.author)

        response = self.client.get(
            reverse("encyclopedia:home")
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

        self.assertIn(
            "private",
            response["Cache-Control"],
        )

    def test_login_rate_limit(self):
        """Repeated authentication requests must be throttled."""

        current_time = time.time()

        login_data = {
            "username": "nonexistent_user",
            "password": "incorrect-password",
        }

        with patch(
            "encyclopedia.middleware.time.time",
            return_value=current_time,
        ):

            for _ in range(10):
                response = self.client.post(
                    reverse("login"),
                    login_data,
                )

                self.assertEqual(
                    response.status_code,
                    200,
                )

            # The eleventh attempt exceeds the rate limit.
            response = self.client.post(
                reverse("login"),
                login_data,
            )

        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)

    def test_species_creation_rate_limit(self):
        """Repeated species creation attempts must be throttled."""

        self.client.force_login(self.author)

        current_time = time.time()

        invalid_data = self.browser_data(
            self.species_data
        )

        invalid_data["source_url"] = ""

        with patch(
            "encyclopedia.middleware.time.time",
            return_value=current_time,
        ):

            for _ in range(10):
                response = self.client.post(
                    reverse("encyclopedia:add_species"),
                    invalid_data,
                )

                self.assertEqual(
                    response.status_code,
                    200,
                )

            response = self.client.post(
                reverse("encyclopedia:add_species"),
                invalid_data,
            )

        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)

    def test_rate_limit_cache_failure(self):
        """Protected operations fail closed during cache failure."""

        self.client.force_login(self.author)

        with patch(
            "encyclopedia.middleware.cache.add",
            side_effect=RuntimeError(
                "Simulated cache failure."
            ),
        ):

            response = self.client.post(
                reverse("encyclopedia:add_species"),
                self.browser_data(self.species_data),
            )

        self.assertEqual(response.status_code, 503)

        self.assertFalse(
            Species.objects.filter(
                scientific_name="Testus frogus"
            ).exists()
        )

    # Public encyclopedia functionality tests

    def test_public_species_access(self):
        """Visitors can read species without registering."""

        revision = self.publish_example()

        response = self.client.get(
            self.species_url()
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, revision.text)
        self.assertContains(response, "Not reviewed")

    def test_species_search(self):
        """The species directory supports common name searches."""

        response = self.client.get(
            reverse("encyclopedia:home"),
            {"q": "Example Frog"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.species.common_name,
        )

    def test_scientific_name_search(self):
        """The species directory supports scientific name searches."""

        response = self.client.get(
            reverse("encyclopedia:home"),
            {"q": self.species.scientific_name},
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.species.common_name,
        )

    def test_community_created_species_publicly_accessible(self):
        """Community-created species are immediately readable."""

        species = self.publish_example_species()

        response = self.client.get(
            self.species_url(species)
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            species.common_name,
        )

        self.assertContains(
            response,
            species.scientific_name,
        )

    def test_homepage_contains_publication_link(self):
        """Visitors must be able to find the publication page."""

        response = self.client.get(
            reverse("encyclopedia:home")
        )

        self.assertContains(
            response,
            reverse("encyclopedia:add_species"),
        )

    def test_species_publication_form_access(self):
        """Registered contributors can access the species form."""

        self.client.force_login(self.author)

        response = self.client.get(
            reverse("encyclopedia:add_species")
        )

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "encyclopedia/species_form.html",
        )