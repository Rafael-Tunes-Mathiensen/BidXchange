"""RF24: consulta de usuários e organizações pela equipe autorizada."""

from uuid import uuid4

from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from accounts.models import Organization, OrganizationMembership, User
from bidxchange.models import AuditEvent
from bidxchange.services.audit import record_audit


class AdminDirectoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            email="gestora@example.com", full_name="Gestora", is_staff=True
        )
        cls.staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="accounts", codename="change_user"
            )
        )
        cls.support_only = User.objects.create_user(
            email="suporte@example.com", full_name="Suporte", is_staff=True
        )
        cls.ana = User.objects.create_user(
            email="ana@escola.example.com", full_name="Ana Compras", password="x"
        )
        cls.bruno = User.objects.create_user(
            email="bruno@fornece.example.com", full_name="Bruno Vendas", password="x"
        )
        cls.pending = User.objects.create_user(
            email="pendente@example.com", full_name="Pendente", is_active=False
        )
        cls.school = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Estadual Modelo",
            cnpj="12345678000195",
            email="escola@example.com",
            address="Rua A, 1",
        )
        cls.vendor = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Papelaria Central",
            cnpj="98765432000198",
            email="papelaria@example.com",
            address="Rua B, 2",
            is_active=False,
        )
        cls.ana_membership = OrganizationMembership.objects.create(
            organization=cls.school,
            user=cls.ana,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=cls.vendor,
            user=cls.bruno,
            role=OrganizationMembership.Role.OWNER,
        )
        record_audit(
            actor=cls.ana,
            action="organization.updated",
            target_type="accounts.Organization",
            target_id=cls.school.pk,
        )
        record_audit(
            actor=cls.bruno,
            action="organization.updated",
            target_type="accounts.Organization",
            target_id=cls.vendor.pk,
        )

    def setUp(self):
        self.url = reverse("core:admin-directory")

    def test_common_profiles_are_denied(self):
        urls = (
            self.url,
            reverse("core:admin-directory-user", args=[self.ana.pk]),
            reverse("core:admin-directory-organization", args=[self.school.pk]),
        )
        for url in urls:
            with self.subTest(url=url, actor="anônimo"):
                self.client.logout()
                self.assertEqual(self.client.get(url).status_code, 302)
            for actor in (self.ana, self.support_only):
                with self.subTest(url=url, actor=actor.email):
                    self.client.force_login(actor)
                    self.assertEqual(self.client.get(url).status_code, 403)
        self.assertFalse(
            AuditEvent.objects.filter(action="admin.directory_viewed").exists()
        )

    def test_search_by_name_email_organization_and_cnpj(self):
        self.client.force_login(self.staff)
        cases = (
            ("Ana", [self.ana], []),
            ("fornece.example", [self.bruno], []),
            ("Escola Estadual", [self.ana], [self.school]),
            ("98.765.432", [], [self.vendor]),
        )
        for query, users, organizations in cases:
            with self.subTest(query=query):
                response = self.client.get(self.url, {"q": query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    list(response.context["users_page"].object_list), users
                )
                self.assertEqual(
                    list(response.context["organizations_page"].object_list),
                    organizations,
                )

    def test_organization_count_is_not_inflated_by_the_search(self):
        OrganizationMembership.objects.create(
            organization=self.vendor,
            user=self.ana,
            role=OrganizationMembership.Role.MEMBER,
        )
        self.client.force_login(self.staff)

        for query in ("", "Ana", "Escola"):
            with self.subTest(query=query):
                response = self.client.get(self.url, {"q": query, "escopo": "usuarios"})
                listed = {
                    account.pk: account.organization_count
                    for account in response.context["users_page"].object_list
                }
                self.assertEqual(listed[self.ana.pk], 2)

    def test_staff_accounts_are_not_listed(self):
        self.client.force_login(self.staff)

        response = self.client.get(self.url, {"q": "example.com"})

        listed = list(response.context["users_page"].object_list)
        self.assertNotIn(self.staff, listed)
        self.assertNotIn(self.support_only, listed)

    def test_filters_by_scope_status_kind_and_activity(self):
        self.client.force_login(self.staff)

        response = self.client.get(
            self.url, {"escopo": "usuarios", "situacao": "pendente"}
        )
        self.assertEqual(
            list(response.context["users_page"].object_list), [self.pending]
        )
        self.assertIsNone(response.context["organizations_page"])

        response = self.client.get(
            self.url, {"escopo": "organizacoes", "tipo": "SUPPLIER", "ativa": "0"}
        )
        self.assertIsNone(response.context["users_page"])
        self.assertEqual(
            list(response.context["organizations_page"].object_list), [self.vendor]
        )

        response = self.client.get(self.url, {"escopo": "invalido", "tipo": "x"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["scope"], "")

    def test_user_detail_shows_memberships_and_history_and_is_audited(self):
        self.client.force_login(self.staff)
        url = reverse("core:admin-directory-user", args=[self.ana.pk])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ana@escola.example.com")
        self.assertContains(response, "Escola Estadual Modelo")
        self.assertContains(response, "Dados da organização atualizados")
        viewed = AuditEvent.objects.get(action="admin.directory_viewed")
        self.assertEqual(viewed.actor, self.staff)
        self.assertEqual(viewed.target_type, "accounts.User")
        self.assertEqual(viewed.target_id, str(self.ana.pk))

    def test_organization_detail_has_only_its_own_history(self):
        self.client.force_login(self.staff)
        url = reverse("core:admin-directory-organization", args=[self.school.pk])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ana Compras")
        self.assertNotContains(response, "Bruno Vendas")
        history = response.context["history"]
        self.assertTrue(history)
        self.assertTrue(all(event.actor == self.ana for event in history))

    def test_unknown_or_staff_records_return_404(self):
        self.client.force_login(self.staff)
        for url in (
            reverse("core:admin-directory-user", args=[uuid4()]),
            reverse("core:admin-directory-user", args=[self.support_only.pk]),
            reverse("core:admin-directory-organization", args=[uuid4()]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
