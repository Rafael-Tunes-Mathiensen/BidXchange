import re

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import Notification


class NotificationReadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="member@example.com", full_name="Membro"
        )
        cls.other_user = get_user_model().objects.create_user(
            email="other@example.com", full_name="Outro membro"
        )
        cls.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição",
            cnpj="12345678000191",
            email="institution@example.com",
        )
        cls.other_organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra instituição",
            cnpj="12345678000192",
            email="other-institution@example.com",
        )
        OrganizationMembership.objects.create(
            user=cls.user, organization=cls.organization
        )
        cls.notification = Notification.objects.create(
            recipient=cls.user,
            title="Atualização da cotação",
            description="Há uma nova proposta.",
            kind="proposal.created",
            target_url=reverse("institution:dashboard"),
        )

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.url = self.open_url(self.notification)
        response = self.client.get(reverse("institution:notifications"))
        self.csrf_token = re.search(
            r'name="csrfmiddlewaretoken" value="([^"]+)"', response.content.decode()
        ).group(1)

    def open_url(self, notification):
        return reverse(
            "institution:notification-open",
            kwargs={"notification_id": notification.pk},
        )

    def assert_unread(self, notification):
        notification.refresh_from_db()
        self.assertIsNone(notification.read_at)

    def test_get_and_head_do_not_mark_notification_as_read(self):
        for method in (self.client.get, self.client.head):
            with self.subTest(method=method.__name__):
                response = method(self.url)
                self.assertEqual(response.status_code, 405)
                self.assert_unread(self.notification)

    def test_post_requires_valid_csrf_token(self):
        for data in (
            {},
            {"csrfmiddlewaretoken": "invalid"},
            {"csrfmiddlewaretoken": "A" * 64},
        ):
            with self.subTest(data=data):
                response = self.client.post(self.url, data)
                self.assertEqual(response.status_code, 403)
                self.assert_unread(self.notification)

    def test_valid_post_marks_read_and_redirects_idempotently(self):
        response = self.client.post(self.url, {"csrfmiddlewaretoken": self.csrf_token})
        self.assertRedirects(response, reverse("institution:dashboard"))
        self.notification.refresh_from_db()
        first_read_at = self.notification.read_at
        self.assertIsNotNone(first_read_at)

        response = self.client.post(self.url, {"csrfmiddlewaretoken": self.csrf_token})
        self.assertRedirects(response, reverse("institution:dashboard"))
        self.notification.refresh_from_db()
        self.assertEqual(self.notification.read_at, first_read_at)

    def test_other_recipient_and_other_organization_are_not_accessible(self):
        for target in (
            {"recipient": self.other_user},
            {"organization": self.other_organization},
        ):
            with self.subTest(target=target):
                notification = Notification.objects.create(
                    **target, title="Restrita", kind="quote.updated"
                )
                response = self.client.post(
                    self.open_url(notification),
                    {"csrfmiddlewaretoken": self.csrf_token},
                )
                self.assertEqual(response.status_code, 404)
                self.assert_unread(notification)

    def test_notification_for_active_organization_can_be_read(self):
        notification = Notification.objects.create(
            organization=self.organization, title="Da equipe", kind="quote.updated"
        )
        response = self.client.post(
            self.open_url(notification), {"csrfmiddlewaretoken": self.csrf_token}
        )
        self.assertRedirects(response, reverse("institution:notifications"))
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_unsafe_target_uses_notifications_fallback(self):
        for target in (
            "https://external.example/path",
            "//external.example/path",
            "javascript:alert(1)",
            "",
        ):
            with self.subTest(target=target):
                self.notification.target_url = target
                self.notification.save(update_fields=["target_url"])
                response = self.client.post(
                    self.url, {"csrfmiddlewaretoken": self.csrf_token}
                )
                self.assertRedirects(response, reverse("institution:notifications"))

    def test_list_uses_post_form_instead_of_mutating_link(self):
        response = self.client.get(reverse("institution:notifications"))
        self.assertContains(response, f'method="post" action="{self.url}"')
        self.assertContains(
            response,
            'class="notification-item__open list-group-item list-group-item-action" '
            'type="submit"',
        )
        self.assertNotContains(response, f'href="{self.url}"')
