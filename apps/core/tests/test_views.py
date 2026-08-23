import uuid

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from apps.core.models import Notification
from apps.core.views import permission_denied
from apps.core.views import server_error as render_500


class HomeViewTests(TestCase):
    def test_home_page_is_available(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "BidXchange")
        self.assertTemplateUsed(response, "core/home.html")

    def test_home_page_has_security_headers(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertNotIn(
            "https://cdn.jsdelivr.net", response.headers["Content-Security-Policy"]
        )


class ErrorPageTests(TestCase):
    @override_settings(DEBUG=False)
    def test_unknown_route_uses_custom_404_page(self):
        response = self.client.get("/rota-que-nao-existe/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Esta rota saiu do mapa.", status_code=404)
        self.assertContains(response, "/rota-que-nao-existe/", status_code=404)
        self.assertContains(response, "editorial-error", status_code=404)
        self.assertContains(response, "css/global.css", status_code=404)
        self.assertContains(
            response,
            f'href="{reverse("core:home")}"',
            status_code=404,
        )

    def test_error_previews_use_branded_403_and_500_pages(self):
        request = RequestFactory().get("/")
        forbidden = permission_denied(request)
        server_error = render_500(request)

        self.assertEqual(forbidden.status_code, 403)
        self.assertIn("outro nível de acesso", forbidden.content.decode())
        self.assertEqual(server_error.status_code, 500)
        self.assertIn("Falha temporária", server_error.content.decode())


class HealthCheckTests(TestCase):
    def test_health_check_returns_minimal_payload(self):
        response = self.client.get(reverse("core:health-check"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_check_rejects_post(self):
        response = self.client.post(reverse("core:health-check"))

        self.assertEqual(response.status_code, 405)


class PublicHelpPagesTests(TestCase):
    def test_support_and_status_are_public_html_pages(self):
        support = self.client.get(reverse("core:support"))
        status = self.client.get(reverse("core:system-status"))

        self.assertEqual(support.status_code, 200)
        self.assertContains(support, "Como podemos ajudar?")
        self.assertEqual(status.status_code, 200)
        self.assertContains(status, "Status da plataforma")

    def test_private_support_requests_still_require_login(self):
        response = self.client.get(reverse("core:support-requests"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("accounts:login")))

    def test_legal_documents_are_public_and_cross_linked(self):
        terms = self.client.get(reverse("core:terms"))
        privacy = self.client.get(reverse("core:privacy"))

        self.assertEqual(terms.status_code, 200)
        self.assertContains(terms, "Termos de Uso")
        self.assertContains(terms, reverse("core:privacy"))
        self.assertEqual(privacy.status_code, 200)
        self.assertContains(privacy, "Política de Privacidade")
        self.assertContains(privacy, reverse("core:terms"))


class NavigationAccessTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="compras@example.com",
            full_name="Equipe de Compras",
            password="uma-senha-local-forte",
        )
        self.staff_user = get_user_model().objects.create_user(
            email="gestao@example.com",
            full_name="Equipe de Gestao",
            password="outra-senha-local-forte",
            is_staff=True,
        )

    def private_urls(self):
        return (
            reverse("dashboard:index"),
            reverse("quotes:list"),
            reverse("quotes:create"),
            reverse("proposals:list"),
            reverse("chat:inbox"),
            reverse("core:favorites"),
            reverse("core:ratings"),
            reverse("core:notifications"),
            reverse("core:votes"),
            reverse("core:support-requests"),
            reverse("accounts:profile"),
            reverse("accounts:team"),
            reverse("accounts:password-change"),
        )

    def private_object_urls(self):
        identifier = uuid.uuid4()
        return (
            reverse("quotes:detail", kwargs={"quote_id": identifier}),
            reverse("proposals:compare", kwargs={"quote_id": identifier}),
            reverse("proposals:detail", kwargs={"proposal_id": identifier}),
            reverse("chat:thread", kwargs={"conversation_id": identifier}),
        )

    def test_public_account_pages_are_available(self):
        public_urls = (
            reverse("accounts:login"),
            reverse("accounts:signup"),
            reverse("accounts:signup-institution"),
            reverse("accounts:signup-supplier"),
            reverse("accounts:password-reset"),
            reverse("accounts:password-reset-done"),
        )

        for url in public_urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_anonymous_users_are_redirected_from_private_pages(self):
        login_url = reverse("accounts:login")

        for url in self.private_urls() + self.private_object_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(login_url))

    def test_authenticated_users_can_navigate_private_pages(self):
        self.client.force_login(self.user)

        for url in self.private_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                if url == reverse("quotes:create"):
                    self.assertEqual(response.status_code, 403)
                else:
                    self.assertEqual(response.status_code, 200)

    def test_workspace_contains_main_navigation(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("dashboard:index"))

        self.assertContains(response, reverse("quotes:list"))
        self.assertContains(response, reverse("proposals:list"))
        self.assertContains(response, reverse("chat:inbox"))
        self.assertContains(response, reverse("accounts:team"))
        self.assertContains(response, "topbar-profile")

    def test_workspace_always_shows_unread_notification_count(self):
        Notification.objects.create(
            recipient=self.user,
            title="Nova atualização",
            description="Uma cotação foi atualizada.",
            kind="quote.updated",
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("dashboard:index"))

        self.assertEqual(response.context["unread_count"], 1)
        self.assertContains(response, "topbar-notifications__badge")

    def test_opening_notification_marks_it_as_read_and_redirects(self):
        notification = Notification.objects.create(
            recipient=self.user,
            title="Nova atualização",
            description="Uma cotação foi atualizada.",
            kind="quote.updated",
            target_url=reverse("core:notifications"),
        )
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "core:notification-open",
                kwargs={"notification_id": notification.pk},
            )
        )

        self.assertRedirects(response, reverse("core:notifications"))
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_real_sections_do_not_show_demonstrative_label(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("quotes:list"))

        self.assertNotContains(response, "Dados demonstrativos do layout")

    def test_reports_require_staff_permission(self):
        reports_url = reverse("core:reports")

        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reports_url).status_code, 403)

        self.client.force_login(self.staff_user)
        self.assertEqual(self.client.get(reports_url).status_code, 200)

    def test_logout_changes_state_only_with_post(self):
        logout_url = reverse("accounts:logout")
        self.client.force_login(self.user)

        self.assertEqual(self.client.get(logout_url).status_code, 405)
        response = self.client.post(logout_url)

        self.assertRedirects(response, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)
