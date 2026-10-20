from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.forms import OrganizationProfileForm
from accounts.models import Organization, OrganizationMembership
from accounts.tests import test_signup
from accounts.tests.mixins import ImmediateEmailDeliveryMixin
from bidxchange.models import Category, SupplierCategory


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SupplierCategorySignupTests(ImmediateEmailDeliveryMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.sports = Category.objects.get(slug="materiais-esportivos")
        self.technology = Category.objects.get(slug="tecnologia")

    def post_supplier(self, **extra):
        data = test_signup.SignupFlowTests.signup_data(email="fornecedor@example.com")
        data.update(extra)
        return self.client.post(
            reverse("accounts:signup-supplier"),
            data,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

    def test_supplier_page_renders_category_step(self):
        response = self.client.get(reverse("accounts:signup-supplier"))

        self.assertContains(response, "<i>03</i> Produtos e serviços", html=False)
        self.assertContains(response, "Materiais esportivos")
        self.assertContains(response, 'name="has_other_supplier_category"')
        self.assertContains(response, "supplier-categories.js")

    def test_institution_page_has_no_category_step(self):
        response = self.client.get(reverse("accounts:signup-institution"))

        self.assertNotIn("supplier_categories", response.context["form"].fields)
        self.assertNotContains(response, "Produtos e serviços")
        self.assertNotContains(response, "supplier-categories.js")

    def test_supplier_signup_persists_multiple_categories_and_other(self):
        response = self.post_supplier(
            supplier_categories=[str(self.sports.pk), str(self.technology.pk)],
            has_other_supplier_category="on",
            other_supplier_category="  Instrumentos musicais  ",
        )

        self.assertEqual(response.status_code, 201)
        organization = Organization.objects.get(email="fornecedor@example.com")
        self.assertEqual(
            set(organization.supplier_categories.values_list("category_id", flat=True)),
            {self.sports.pk, self.technology.pk},
        )
        self.assertEqual(organization.other_supplier_category, "Instrumentos musicais")

    def test_supplier_signup_requires_a_category_or_other(self):
        response = self.post_supplier()

        self.assertEqual(response.status_code, 422)
        self.assertIn("supplier_categories", response.json()["errors"])
        self.assertFalse(Organization.objects.exists())

    def test_other_option_requires_description(self):
        response = self.post_supplier(
            has_other_supplier_category="on", other_supplier_category="   "
        )

        self.assertEqual(response.status_code, 422)
        errors = response.json()["errors"]
        self.assertIn("other_supplier_category", errors)
        self.assertNotIn("supplier_categories", errors)

    def test_other_description_is_ignored_without_other_option(self):
        response = self.post_supplier(
            supplier_categories=[str(self.sports.pk)],
            other_supplier_category="Texto esquecido",
        )

        self.assertEqual(response.status_code, 201)
        organization = Organization.objects.get(email="fornecedor@example.com")
        self.assertEqual(organization.other_supplier_category, "")

    def test_inactive_category_is_rejected(self):
        self.sports.is_active = False
        self.sports.save(update_fields=["is_active"])

        response = self.post_supplier(supplier_categories=[str(self.sports.pk)])

        self.assertEqual(response.status_code, 422)
        self.assertIn("supplier_categories", response.json()["errors"])

    def test_institution_signup_ignores_category_data(self):
        data = test_signup.SignupFlowTests.signup_data(email="escola@example.com")
        data.update(
            supplier_categories=[str(self.sports.pk)],
            has_other_supplier_category="on",
            other_supplier_category="Não se aplica",
        )

        response = self.client.post(reverse("accounts:signup-institution"), data)

        self.assertEqual(response.status_code, 302)
        organization = Organization.objects.get(email="escola@example.com")
        self.assertFalse(SupplierCategory.objects.exists())
        self.assertEqual(organization.other_supplier_category, "")


class SupplierCategoryProfileTests(TestCase):
    def setUp(self):
        self.sports = Category.objects.get(slug="materiais-esportivos")
        self.technology = Category.objects.get(slug="tecnologia")
        self.owner = get_user_model().objects.create_user(
            email="dono@example.com", full_name="Dono", password="test-password"
        )
        self.member = get_user_model().objects.create_user(
            email="membro@example.com", full_name="Membro", password="test-password"
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Esportes Ltda",
            cnpj="04252011000110",
            email="contato@example.com",
            phone="+5511999999999",
            address="Rua A, 1",
            other_supplier_category="Uniformes de competição",
        )
        SupplierCategory.objects.create(supplier=self.supplier, category=self.sports)
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=self.owner,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=self.member,
            role=OrganizationMembership.Role.MEMBER,
        )
        self.url = reverse("supplier:profile")

    def profile_data(self, **extra):
        data = {
            "legal_name": self.supplier.legal_name,
            "trade_name": "",
            "email": self.supplier.email,
            "phone": self.supplier.phone,
            "address": self.supplier.address,
        }
        data.update(extra)
        return data

    def test_profile_shows_current_categories(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.url)

        form = response.context["profile_form"]
        self.assertEqual(form["supplier_categories"].value(), [self.sports.pk])
        self.assertTrue(form["has_other_supplier_category"].value())
        self.assertContains(response, "Uniformes de competição")
        self.assertContains(response, "Produtos e serviços")

    def test_owner_replaces_categories_and_clears_other(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.url,
            self.profile_data(supplier_categories=[str(self.technology.pk)]),
        )

        self.assertRedirects(response, self.url)
        self.supplier.refresh_from_db()
        self.assertEqual(
            list(self.supplier.supplier_categories.values_list("category", flat=True)),
            [self.technology.pk],
        )
        self.assertEqual(self.supplier.other_supplier_category, "")

    def test_profile_requires_at_least_one_category(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.url, self.profile_data())

        self.assertEqual(response.status_code, 200)
        self.assertIn("supplier_categories", response.context["profile_form"].errors)
        self.assertTrue(
            SupplierCategory.objects.filter(
                supplier=self.supplier, category=self.sports
            ).exists()
        )

    def test_non_owner_cannot_change_categories(self):
        self.client.force_login(self.member)

        response = self.client.post(
            self.url,
            self.profile_data(supplier_categories=[str(self.technology.pk)]),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            list(self.supplier.supplier_categories.values_list("category", flat=True)),
            [self.sports.pk],
        )

    def test_institution_profile_has_no_category_fields(self):
        institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola",
            cnpj="11444777000161",
            email="escola@example.com",
            phone="+5511999999999",
            address="Rua B, 2",
        )

        form = OrganizationProfileForm(instance=institution)

        self.assertFalse(form.has_supplier_categories)
        self.assertNotIn("other_supplier_category", form.fields)
