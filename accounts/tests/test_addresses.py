import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse

from accounts.forms import OrganizationProfileForm, OrganizationSignupForm
from accounts.models import Organization
from accounts.services.postal_codes import PostalCodeUnavailable, lookup_postal_code
from accounts.tests import test_signup


class AddressSignupTests(TestCase):
    def test_both_signup_types_persist_normalized_editable_address(self):
        for index, route in enumerate(("signup-institution", "signup-supplier")):
            data = test_signup.SignupFlowTests.signup_data(
                email=f"address{index}@example.com"
            )
            if index:
                data["cnpj"] = "11.444.777/0001-61"
                data["has_other_supplier_category"] = "on"
                data["other_supplier_category"] = "Materiais diversos"
            data["street"] = "Rua revisada pelo usuário"
            with patch("accounts.services.postal_codes.urlopen") as upstream:
                response = self.client.post(reverse(f"accounts:{route}"), data)
            upstream.assert_not_called()
            self.assertEqual(response.status_code, 302)
            organization = Organization.objects.get(email=data["email"])
            self.assertEqual(organization.postal_code, "01001000")
            self.assertEqual(organization.street, data["street"])
            self.assertIn("São Paulo/SP", organization.address)

    def test_backend_rejects_invalid_missing_and_partial_address(self):
        for field, value in (
            ("postal_code", "0100A000"),
            ("postal_code", "123"),
            ("state", "ZZ"),
            ("number", ""),
            ("city", ""),
            ("district", ""),
            ("street", "x" * 151),
        ):
            with self.subTest(field=field, value=value):
                data = test_signup.SignupFlowTests.signup_data(
                    email="invalid@example.com"
                )
                data[field] = value
                response = self.client.post(
                    reverse("accounts:signup-institution"),
                    data,
                    HTTP_X_REQUESTED_WITH="XMLHttpRequest",
                )
                self.assertEqual(response.status_code, 422)
                self.assertIn(field, response.json()["errors"])
                self.assertFalse(Organization.objects.exists())

    def test_legacy_address_can_be_preserved_and_upgraded_in_profile(self):
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola",
            cnpj="04252011000110",
            email="legacy@example.com",
            phone="+5511999999999",
            address="Texto antigo intacto",
        )
        data = {
            "legal_name": "Escola",
            "trade_name": "",
            "email": organization.email,
            "phone": organization.phone,
            "address": organization.address,
        }
        form = OrganizationProfileForm(data, instance=organization)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["address"], "Texto antigo intacto")
        data["postal_code"] = "01001-000"
        form = OrganizationProfileForm(data, instance=organization)
        self.assertFalse(form.is_valid())
        data.update(
            {
                name: value
                for name, value in test_signup.SignupFlowTests.signup_data(
                    email="ignored@example.com"
                ).items()
                if name
                in (
                    "postal_code",
                    "street",
                    "number",
                    "complement",
                    "district",
                    "city",
                    "state",
                )
            }
        )
        form = OrganizationProfileForm(data, instance=organization)
        self.assertTrue(form.is_valid(), form.errors)
        updated = form.save()
        self.assertEqual(updated.postal_code, "01001000")
        self.assertIn("São Paulo/SP", updated.address)


class PostalCodeLookupTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("accounts:postal-code-lookup")

    @staticmethod
    def response(payload):
        return BytesIO(json.dumps(payload).encode())

    def test_success_is_cached_and_only_allowed_fields_are_returned(self):
        payload = {
            "cep": "01001-000",
            "logradouro": "Praça da Sé",
            "bairro": "Sé",
            "localidade": "São Paulo",
            "uf": "SP",
            "ibge": "3550308",
        }
        with patch(
            "accounts.services.postal_codes.urlopen",
            return_value=self.response(payload),
        ) as upstream:
            result = self.client.get(self.url, {"cep": "01001-000"})
            second = self.client.get(self.url, {"cep": "01001000"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), second.json())
        self.assertEqual(set(result.json()), {"street", "district", "city", "state"})
        self.assertEqual(upstream.call_count, 1)
        self.assertEqual(upstream.call_args.kwargs["timeout"], 4)
        self.assertEqual(
            upstream.call_args.args[0].full_url,
            "https://viacep.com.br/ws/01001000/json/",
        )

    def test_invalid_cep_never_calls_upstream_and_post_is_rejected(self):
        with patch("accounts.services.postal_codes.urlopen") as upstream:
            for cep in ("abc", "123456789", "https://example.com", "１２３４５６７８"):
                self.assertEqual(
                    self.client.get(self.url, {"cep": cep}).status_code, 400
                )
        upstream.assert_not_called()
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_not_found_and_unavailable_allow_manual_fallback(self):
        with patch(
            "accounts.services.postal_codes.urlopen",
            return_value=self.response({"erro": True}),
        ):
            self.assertEqual(
                self.client.get(self.url, {"cep": "99999999"}).status_code, 404
            )
        with patch(
            "accounts.services.postal_codes.urlopen", side_effect=URLError("offline")
        ):
            response = self.client.get(self.url, {"cep": "01001000"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("manualmente", response.json()["message"])

    def test_malformed_or_mismatched_provider_response_is_unavailable(self):
        for payload in (
            [],
            {"cep": "bad"},
            {"cep": 1001000, "uf": "SP"},
            {"cep": "99999-999", "uf": "SP"},
            {"cep": "01001-000", "uf": "ZZ"},
        ):
            with (
                self.subTest(payload=payload),
                patch(
                    "accounts.services.postal_codes.urlopen",
                    return_value=self.response(payload),
                ),
            ):
                with self.assertRaises(PostalCodeUnavailable):
                    lookup_postal_code("01001000")

    def test_rate_limit_prevents_upstream_request(self):
        cache.set("postal-code-rate:127.0.0.1", 30, 60)
        with patch("accounts.services.postal_codes.urlopen") as upstream:
            self.assertEqual(
                self.client.get(self.url, {"cep": "01001000"}).status_code, 429
            )
        upstream.assert_not_called()

    def test_all_registration_steps_are_visible_without_javascript(self):
        form = OrganizationSignupForm(organization_kind=Organization.Kind.INSTITUTION)
        self.assertTrue(form.fields["postal_code"].required)
        self.assertTrue(form.fields["state"].required)


class StructuredAddressMigrationTests(TransactionTestCase):
    def test_upgrade_preserves_legacy_text_without_inventing_components(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [("accounts", "0011_merge_20260902_2104")]
        try:
            executor.migrate(previous)
            old_model = executor.loader.project_state(previous).apps.get_model(
                "accounts", "Organization"
            )
            legacy = old_model.objects.create(
                kind="INSTITUTION",
                legal_name="Escola antiga",
                cnpj="04252011000110",
                email="legacy-migration@example.com",
                phone="+5511999999999",
                address="Endereço antigo sem formato",
            )
            MigrationExecutor(connection).migrate(latest)
            upgraded = Organization.objects.get(pk=legacy.pk)
            self.assertEqual(upgraded.address, "Endereço antigo sem formato")
            for field in (
                "postal_code",
                "street",
                "number",
                "complement",
                "district",
                "city",
                "state",
            ):
                self.assertEqual(getattr(upgraded, field), "")
        finally:
            MigrationExecutor(connection).migrate(latest)
