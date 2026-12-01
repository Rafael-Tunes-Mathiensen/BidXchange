from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Organization
from bidxchange.models import AuditEvent, Category, Proposal, Quote


@override_settings(TIME_ZONE="America/Sao_Paulo")
class AdminReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = datetime(2026, 5, 11, 12, tzinfo=UTC)
        cls.period_start = datetime(2026, 5, 10, 3, tzinfo=UTC)
        cls.period_end = cls.period_start + timedelta(days=1, microseconds=-1)
        users = get_user_model().objects
        cls.staff = users.create_user(email="staff@example.test", is_staff=True)
        cls.owner = users.create_user(
            email="owner@example.test", date_joined=cls.period_start
        )
        cls.inactive = users.create_user(
            email="inactive@example.test", date_joined=cls.period_end, is_active=False
        )
        cls.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola",
            cnpj="12345678000190",
        )
        cls.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Comércio",
            cnpj="12345678000191",
        )
        Organization.objects.filter(
            pk__in=(cls.institution.pk, cls.supplier.pk)
        ).update(created_at=cls.period_start)
        category = Category.objects.create(name="Material RF21", slug="material-rf21")

        def quote(title, created_at, closes_at):
            item = Quote.objects.create(
                title=title,
                institution=cls.institution,
                category=category,
                created_by=cls.owner,
                quantity=1,
                unit="unidade",
                status=Quote.Status.OPEN,
                opens_at=cls.now - timedelta(days=5),
                closes_at=closes_at,
                delivery_deadline=cls.now.date() + timedelta(days=8),
            )
            Quote.objects.filter(pk=item.pk).update(created_at=created_at)
            return item

        cls.ends_now = quote("Termina agora", cls.period_start, cls.now)
        cls.ends_later = quote(
            "Termina depois", cls.period_end, cls.now + timedelta(microseconds=1)
        )
        created_before = quote(
            "Criada antes",
            cls.period_start - timedelta(microseconds=1),
            cls.now - timedelta(days=1),
        )
        quote(
            "Criada depois",
            cls.period_end + timedelta(microseconds=1),
            cls.now - timedelta(days=1),
        )
        proposal = Proposal.objects.create(
            quote=created_before,
            supplier=cls.supplier,
            submitted_by=cls.owner,
            amount=10,
            delivery_date=created_before.delivery_deadline,
            issues_tax_document=True,
            status=Proposal.Status.SELECTED,
        )
        Proposal.objects.filter(pk=proposal.pk).update(created_at=cls.period_end)

    def setUp(self):
        self.url = reverse("core:admin-reports")
        self.client.force_login(self.staff)

    def get_report(self, subject, **filters):
        return self.client.get(
            self.url,
            {
                "assunto": subject,
                "inicio": "2026-05-10",
                "fim": "2026-05-10",
                **filters,
            },
        )

    def test_staff_access_applies_to_filtered_reports(self):
        self.client.logout()
        self.assertEqual(self.get_report("usuarios").status_code, 302)
        self.client.force_login(self.owner)
        self.assertEqual(self.get_report("usuarios").status_code, 403)

    def test_quote_filters_combine_local_dates_and_deadline_without_writing(self):
        before = AuditEvent.objects.count()
        with patch("bidxchange.selectors.reports.timezone.now", return_value=self.now):
            report = self.get_report("cotacoes")
            expired = self.get_report("cotacoes", situacao="VENCIDAS")
            overview = self.client.get(self.url)

        self.assertEqual(report.context["report_total"], 2)
        counts = dict(report.context["report_counts"])
        self.assertEqual(counts["Aberta"], 1)
        self.assertEqual(counts["Vencidas"], 1)
        self.assertEqual(counts["Encerrada sem escolha"], 0)
        self.assertEqual(expired.context["report_counts"], (("Vencidas", 1),))
        indicators = dict(row["cells"] for row in overview.context["rows"])
        self.assertEqual(indicators["Cotações abertas"], "1")
        self.assertEqual(indicators["Cotações vencidas ainda abertas"], "3")
        self.ends_now.refresh_from_db()
        self.assertEqual(self.ends_now.status, Quote.Status.OPEN)
        self.assertIsNone(self.ends_now.closed_at)
        self.assertEqual(AuditEvent.objects.count(), before)
        self.assertNotContains(report, self.ends_now.title)

    def test_proposals_use_their_own_creation_date_and_recorded_status(self):
        report = self.get_report("propostas", situacao=Proposal.Status.SELECTED)
        self.assertEqual(report.context["report_counts"], (("Selecionada", 1),))
        empty = self.get_report("propostas", situacao=Proposal.Status.ACTIVE)
        self.assertEqual(empty.context["report_total"], 0)
        self.assertContains(empty, "Nenhum registro corresponde aos filtros")

    def test_supplier_and_institution_reports_isolate_organizations_by_kind(self):
        self.supplier.is_active = False
        self.supplier.save(update_fields=["is_active"])
        suppliers = self.get_report("fornecedores", situacao="INATIVOS")
        institutions = self.get_report("instituicoes", situacao="INATIVOS")
        self.assertEqual(suppliers.context["report_counts"], (("Inativos", 1),))
        self.assertEqual(institutions.context["report_counts"], (("Inativos", 0),))
        self.assertNotContains(suppliers, self.supplier.legal_name)

    def test_users_use_join_date_and_display_aggregate_without_personal_data(self):
        report = self.get_report("usuarios")
        self.assertEqual(
            dict(report.context["report_counts"]), {"Ativos": 1, "Inativos": 1}
        )
        self.assertNotContains(report, self.owner.email)
        self.assertNotContains(report, self.inactive.email)

    def test_invalid_interval_subject_and_incompatible_status_do_not_show_results(self):
        for subject, filters, invalid_field in (
            ("cotacoes", {"inicio": "2026-05-11"}, "fim"),
            ("propostas", {"situacao": Quote.Status.OPEN}, "situacao"),
            ("cotacoes", {"fim": "amanhã"}, "fim"),
            ("inexistente", {}, "assunto"),
        ):
            with self.subTest(subject=subject, filters=filters):
                report = self.get_report(subject, **filters)
                self.assertIn(invalid_field, report.context["report_form"].errors)
                self.assertNotIn("report_counts", report.context)
                self.assertNotContains(
                    report, "Nenhum registro corresponde aos filtros"
                )
