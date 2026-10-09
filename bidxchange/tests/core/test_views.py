import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from accounts.public_views import permission_denied
from accounts.public_views import server_error as render_500
from bidxchange.models import Category, Notification, Quote


class HomeViewTests(TestCase):
    def test_home_page_is_available(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "BidXchange")
        self.assertTemplateUsed(response, "accounts/home.html")
        self.assertTemplateUsed(response, "accounts/partials/header.html")
        self.assertContains(response, 'id="main-navigation"', count=1)
        self.assertContains(response, "ui/css/header.css")

    def test_home_page_has_security_headers(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertNotIn(
            "https://cdn.jsdelivr.net", response.headers["Content-Security-Policy"]
        )

    def test_authenticated_staff_can_open_workspace_or_logout_from_home(self):
        admin_user = get_user_model().objects.create_user(
            email="admin@example.com",
            full_name="Administração BidXchange",
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("core:home"))

        self.assertContains(response, "Administração BidXchange")
        self.assertContains(response, "Administrador")
        self.assertContains(response, f'href="{reverse("core:workspace-entry")}"')
        self.assertContains(response, f'action="{reverse("accounts:logout")}"')
        self.assertContains(response, "Abrir painel")
        self.assertNotContains(response, "Abrir Admin")
        self.assertContains(response, "Sair")


class ErrorPageTests(TestCase):
    def test_admin_route_is_not_exposed_for_any_session(self):
        user_model = get_user_model()
        users = (
            None,
            user_model.objects.create_user(email="usuario@example.com"),
            user_model.objects.create_user(email="staff@example.com", is_staff=True),
        )

        for user in users:
            with self.subTest(user=user):
                if user is None:
                    self.client.logout()
                else:
                    self.client.force_login(user)

                self.assertEqual(self.client.get("/admin/").status_code, 404)

    @override_settings(DEBUG=False)
    def test_unknown_route_uses_custom_404_page(self):
        response = self.client.get("/rota-que-nao-existe/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "accounts/errors/404.html")
        self.assertContains(response, "Esta rota saiu do mapa.", status_code=404)
        self.assertContains(response, "/rota-que-nao-existe/", status_code=404)
        self.assertContains(response, "editorial-error", status_code=404)
        self.assertContains(response, "editorial-error--not-found", status_code=404)
        self.assertContains(response, 'id="main-navigation"', status_code=404)
        self.assertContains(response, "site-footer--compact", status_code=404)
        self.assertContains(response, "ui/css/global.css", status_code=404)
        self.assertContains(
            response, "accounts/images/404-error-rafiki.svg", status_code=404
        )
        self.assertContains(
            response,
            "https://storyset.com/illustration/404-error/rafiki",
            status_code=404,
        )
        self.assertContains(
            response,
            "Ilustração de erro 404 por Storyset",
            status_code=404,
        )
        self.assertContains(
            response,
            f'href="{reverse("core:home")}"',
            status_code=404,
        )

    def test_404_compact_footer_css_contract(self):
        stylesheet_path = finders.find("ui/css/global.css")

        self.assertIsNotNone(stylesheet_path)
        with open(stylesheet_path, encoding="utf-8") as stylesheet:
            css = stylesheet.read()

        self.assertRegex(
            css,
            r"(?s)\.site-footer--compact \.site-footer__inner\s*\{[^}]*"
            r"min-height:\s*112px",
        )
        self.assertRegex(
            css,
            r"(?s)\.site-footer--compact \.site-footer__inner\s*\{[^}]*"
            r"flex-flow:\s*row wrap",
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
    def test_public_login_and_signup_aliases_point_to_accounts_pages(self):
        self.assertRedirects(
            self.client.get("/login/"),
            reverse("accounts:login"),
        )
        self.assertRedirects(
            self.client.get("/cadastro/"),
            reverse("accounts:signup"),
        )
        self.assertRedirects(
            self.client.get("/conta/"),
            reverse("accounts:login"),
        )

    def test_support_is_a_public_html_page(self):
        support = self.client.get(reverse("core:support"))

        self.assertEqual(support.status_code, 200)
        self.assertContains(support, "Como podemos ajudar?")
        self.assertTemplateUsed(support, "accounts/partials/header.html")
        self.assertContains(support, 'id="main-navigation"', count=1)
        self.assertContains(support, "ui/css/header.css")

    def test_public_pages_share_the_canonical_header(self):
        for route_name in ("core:home", "core:support", "core:terms", "core:privacy"):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))

                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, "accounts/partials/header.html")
                self.assertContains(
                    response,
                    f'href="{reverse("core:home")}#como-funciona"',
                )
                self.assertContains(response, 'class="navbar-toggler"', count=1)

    def test_private_support_requests_still_require_login(self):
        response = self.client.get(reverse("core:workspace-support"))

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
            full_name="Equipe de Gestão",
            password="outra-senha-local-forte",
            is_staff=True,
        )
        self.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Navegação",
            cnpj="12345678000901",
            email="compras-organizacao@example.com",
            address="Rua da Instituição, 10",
        )
        self.staff_organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Gestão",
            cnpj="12345678000902",
            email="gestao-organizacao@example.com",
            address="Rua da Gestão, 20",
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=self.staff_organization,
            user=self.staff_user,
            role=OrganizationMembership.Role.OWNER,
        )

    def private_urls(self):
        return (
            reverse("institution:dashboard"),
            reverse("institution:quote-list"),
            reverse("institution:quote-create"),
            reverse("institution:proposal-list"),
            reverse("institution:chat-inbox"),
            reverse("institution:favorites"),
            reverse("institution:ratings"),
            reverse("institution:notifications"),
            reverse("institution:votes"),
            reverse("institution:support"),
            reverse("institution:profile"),
            reverse("institution:team"),
            reverse("institution:password-change"),
        )

    def private_object_urls(self):
        identifier = uuid.uuid4()
        return (
            reverse("institution:quote-detail", kwargs={"quote_id": identifier}),
            reverse("institution:proposal-compare", kwargs={"quote_id": identifier}),
            reverse("institution:proposal-detail", kwargs={"proposal_id": identifier}),
            reverse("institution:chat-thread", kwargs={"conversation_id": identifier}),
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

    def test_password_reset_page_uses_storyset_layout_and_credit(self):
        response = self.client.get(reverse("accounts:password-reset"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "accounts/registration/password_reset_form.html"
        )
        self.assertTemplateUsed(response, "accounts/partials/header.html")
        self.assertContains(response, 'class="password-reset-page"')
        self.assertContains(response, "site-footer--compact")
        self.assertContains(response, "accounts/images/forgot-password-rafiki.svg")
        self.assertContains(
            response,
            "https://storyset.com/illustration/forgot-password/rafiki",
        )
        self.assertContains(
            response,
            "Ilustração de recuperação de senha por Storyset",
        )

    def test_email_verification_sent_page_uses_mail_storyset_illustration(self):
        response = self.client.get(reverse("accounts:email-verification-sent"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/email_verification_sent.html")
        self.assertContains(response, 'class="email-verification-sent-page"')
        self.assertContains(
            response,
            "bidxchange/images/quote-wizard/mail-rafiki.svg",
        )
        self.assertContains(
            response,
            "https://storyset.com/illustration/mail/rafiki",
        )
        self.assertContains(response, "Ilustração de e-mail por Storyset")

    def test_invalid_email_confirmation_uses_problem_solving_illustration(self):
        response = self.client.get(
            reverse("accounts:email-confirm", kwargs={"token": "invalid-token"})
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/email_confirmation.html")
        self.assertContains(response, "accounts/images/problem-solving-rafiki.svg")
        self.assertContains(
            response,
            "https://storyset.com/illustration/problem-solving/rafiki",
        )
        self.assertContains(
            response,
            "Ilustração de confirmação indisponível por Storyset",
        )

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
                self.assertEqual(response.status_code, 200)

    def test_workspace_contains_main_navigation(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:dashboard"))

        self.assertContains(response, reverse("institution:quote-list"))
        self.assertContains(response, reverse("institution:proposal-list"))
        self.assertContains(response, reverse("institution:chat-inbox"))
        self.assertContains(response, reverse("institution:team"))
        self.assertContains(response, "topbar-profile")

    def test_workspace_always_shows_unread_notification_count(self):
        Notification.objects.create(
            recipient=self.user,
            title="Nova atualização",
            description="Uma cotação foi atualizada.",
            kind="quote.updated",
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:dashboard"))

        self.assertEqual(response.context["unread_count"], 1)
        self.assertContains(response, "topbar-notifications__badge")

    def test_opening_notification_marks_it_as_read_and_redirects(self):
        notification = Notification.objects.create(
            recipient=self.user,
            title="Nova atualização",
            description="Uma cotação foi atualizada.",
            kind="quote.updated",
            target_url=reverse("institution:notifications"),
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "institution:notification-open",
                kwargs={"notification_id": notification.pk},
            )
        )

        self.assertRedirects(response, reverse("institution:notifications"))
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_real_sections_do_not_show_demonstrative_label(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:quote-list"))

        self.assertNotContains(response, "Dados demonstrativos do layout")
        self.assertNotContains(response, "data-quote-create-primary")
        self.assertNotContains(response, "data-quote-create-fallback")
        self.assertContains(response, "Nova cotação", count=1)

    def test_quote_list_fallback_is_available_when_quotes_exist(self):
        now = timezone.now()
        category = Category.objects.create(
            name="Categoria Lista",
            slug="categoria-lista",
        )
        Quote.objects.create(
            institution=self.organization,
            category=category,
            created_by=self.user,
            title="Cotação existente",
            description="Descrição da cotação existente.",
            quantity=1,
            unit="unidade",
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=2),
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=Quote.Status.OPEN,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:quote-list"))

        self.assertContains(response, "data-quote-create-primary", count=1)
        self.assertContains(response, "data-quote-create-fallback hidden", count=1)

    def test_reports_require_staff_permission(self):
        reports_url = reverse("institution:reports")

        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reports_url).status_code, 403)

        self.client.force_login(self.staff_user)
        response = self.client.get(reports_url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Django Admin")
        self.assertNotContains(response, "/admin/")

    def test_logout_changes_state_only_with_post(self):
        logout_url = reverse("accounts:logout")
        self.client.force_login(self.user)

        self.assertEqual(self.client.get(logout_url).status_code, 405)
        response = self.client.post(logout_url)

        self.assertRedirects(response, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_authenticated_account_without_organization_gets_explanation(self):
        user_without_organization = get_user_model().objects.create_user(
            email="sem-organizacao@example.com",
            full_name="Conta sem Organização",
        )
        self.client.force_login(user_without_organization)

        response = self.client.get(reverse("core:workspace-entry"))

        self.assertRedirects(response, reverse("core:workspace-unavailable"))
        unavailable = self.client.get(reverse("core:workspace-unavailable"))
        self.assertContains(unavailable, "ainda não possui uma organização ativa")

    def test_staff_account_without_organization_gets_explanation(self):
        staff_without_organization = get_user_model().objects.create_user(
            email="staff-sem-organizacao@example.com",
            full_name="Staff sem Organização",
            is_staff=True,
            password="Senha-Admin-2026!",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": staff_without_organization.email,
                "password": "Senha-Admin-2026!",
            },
        )

        self.assertRedirects(response, reverse("core:workspace-unavailable"))

    def test_staff_account_with_organization_opens_its_workspace(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.staff_user.email,
                "password": "outra-senha-local-forte",
            },
        )

        self.assertRedirects(response, reverse("institution:dashboard"))
