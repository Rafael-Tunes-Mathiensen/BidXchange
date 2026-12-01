import csv
from datetime import UTC, datetime, timedelta
from time import time
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from bidxchange.models import AdministrativeReport
from bidxchange.services.reports import REPORT_PREVIEW_MAX_AGE
from bidxchange.views.pagination import PAGE_SIZE


class AdministrativeReportHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.staff = users.create_user(email="staff@example.test", is_staff=True)
        cls.other_staff = users.create_user(email="other@example.test", is_staff=True)
        cls.user = users.create_user(
            email="owner@example.test",
            date_joined=datetime(2026, 4, 25, 12, tzinfo=UTC),
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.reports_url = reverse("core:admin-reports")
        self.history_url = reverse("core:admin-report-history")

    def get_preview(self, client=None, **filters):
        client = client or self.client
        return client.get(
            self.reports_url,
            {
                "assunto": "usuarios",
                "inicio": "2026-04-25",
                "fim": "2026-04-25",
                "situacao": "ATIVOS",
                **filters,
            },
        )

    def detail_url(self, report_id):
        return reverse("core:admin-report-detail", kwargs={"report_id": report_id})

    def save_preview(self, token):
        return self.client.post(self.reports_url, {"preview_token": token})

    def export_preview(self, token):
        return self.client.post(
            self.reports_url, {"preview_token": token, "export_csv": "1"}
        )

    def export_url(self, report_id):
        return reverse("core:admin-report-export", kwargs={"report_id": report_id})

    def test_csv_preserves_the_selected_preview_and_saved_report(self):
        generated_at = datetime(2026, 4, 25, 18, 7, tzinfo=UTC)
        with patch(
            "bidxchange.views.system_admin.timezone.now", return_value=generated_at
        ):
            preview = self.get_preview()
        token = preview.context["preview_token"]
        self.assertContains(preview, "Baixar CSV")

        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.assertEqual(self.get_preview().context["report_total"], 0)
        with patch("bidxchange.views.system_admin.get_report_counts") as live_counts:
            exported_preview = self.export_preview(token)
        live_counts.assert_not_called()
        self.assertFalse(AdministrativeReport.objects.exists())

        self.save_preview(token)
        report = AdministrativeReport.objects.get()
        self.client.force_login(self.other_staff)
        self.assertContains(
            self.client.get(self.detail_url(report.pk)), self.export_url(report.pk)
        )
        with patch("bidxchange.views.system_admin.get_report_counts") as live_counts:
            exported_saved = self.client.get(self.export_url(report.pk))
        live_counts.assert_not_called()

        for response in (exported_preview, exported_saved):
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.headers["Content-Type"], "text/csv; charset=utf-8"
            )
            self.assertEqual(
                response.headers["Content-Disposition"],
                'attachment; filename="relatorio-administrativo.csv"',
            )
            self.assertIn("private", response.headers["Cache-Control"])
            self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertTrue(response.content.startswith(b"\xef\xbb\xbf"))
            rows = list(csv.reader(response.content.decode("utf-8-sig").splitlines()))
            self.assertEqual(
                rows,
                [
                    [
                        "Assunto",
                        "Criado a partir de",
                        "Criado até",
                        "Gerado em",
                        "Filtro de situação",
                        "Situação",
                        "Quantidade",
                    ],
                    [
                        "Usuários",
                        "2026-04-25",
                        "2026-04-25",
                        generated_at.isoformat(),
                        "Ativos",
                        "Ativos",
                        "1",
                    ],
                ],
            )

    def test_csv_includes_zero_counts_and_leaves_unspecified_dates_blank(self):
        preview = self.get_preview(assunto="propostas", inicio="", fim="", situacao="")
        response = self.export_preview(preview.context["preview_token"])
        rows = list(csv.reader(response.content.decode("utf-8-sig").splitlines()))
        self.assertGreater(len(rows), 2)
        self.assertEqual(
            [(row[5], int(row[6])) for row in rows[1:]],
            list(preview.context["report_counts"]),
        )
        self.assertTrue(all(row[:3] == ["Propostas", "", ""] for row in rows[1:]))
        self.assertTrue(all(row[4] == "Todas" and row[6] == "0" for row in rows[1:]))

    def test_exports_require_staff_and_the_preview_belongs_to_its_creator(self):
        token = self.get_preview().context["preview_token"]
        self.save_preview(token)
        saved_url = self.export_url(AdministrativeReport.objects.get().pk)
        self.assertEqual(self.client.get(self.export_url(uuid4())).status_code, 404)
        self.assertEqual(self.client.post(saved_url).status_code, 405)

        self.client.force_login(self.other_staff)
        self.assertEqual(self.export_preview(token).status_code, 403)
        self.client.force_login(self.user)
        self.assertEqual(self.export_preview(token).status_code, 403)
        self.assertEqual(self.client.get(saved_url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.export_preview(token).status_code, 302)
        self.assertEqual(self.client.get(saved_url).status_code, 302)

    def test_export_rejects_missing_invalid_and_expired_previews_and_requires_csrf(
        self,
    ):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        token_time = time()
        with patch("django.core.signing.time.time", return_value=token_time):
            token = self.get_preview(client).context["preview_token"]
        self.assertEqual(
            client.post(
                self.reports_url, {"preview_token": token, "export_csv": "1"}
            ).status_code,
            403,
        )
        response = client.post(
            self.reports_url,
            {
                "preview_token": token,
                "export_csv": "1",
                "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
            },
        )
        self.assertEqual(response.status_code, 200)

        with patch(
            "django.core.signing.time.time",
            return_value=token_time + REPORT_PREVIEW_MAX_AGE + 1,
        ):
            for invalid_token in ("", f"x{token}", token):
                with self.subTest(token=invalid_token):
                    response = self.export_preview(invalid_token)
                    self.assertContains(
                        response,
                        "Gere o relatório novamente antes de exportá-lo.",
                        status_code=400,
                    )
        self.assertFalse(AdministrativeReport.objects.exists())

    def test_explicit_save_preserves_the_displayed_counts_filters_labels_and_time(self):
        generated_at = datetime(2026, 4, 25, 18, 7, tzinfo=UTC)
        with patch(
            "bidxchange.views.system_admin.timezone.now", return_value=generated_at
        ):
            preview = self.get_preview()

        self.assertEqual(preview.context["report_counts"], (("Ativos", 1),))
        self.assertContains(preview, "Salvar no histórico")
        self.assertFalse(AdministrativeReport.objects.exists())

        # Mude a fonte antes de salvar para provar que o POST preserva a prévia.
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.assertEqual(self.get_preview().context["report_total"], 0)

        token = preview.context["preview_token"]
        saved = self.save_preview(token)
        report = AdministrativeReport.objects.get()
        self.assertRedirects(saved, self.detail_url(report.pk))
        self.assertEqual(report.generated_at, generated_at)
        self.assertEqual(report.subject, "usuarios")
        self.assertEqual(report.subject_label, "Usuários")
        self.assertEqual(report.period_start.isoformat(), "2026-04-25")
        self.assertEqual(report.period_end.isoformat(), "2026-04-25")
        self.assertEqual(report.status, "ATIVOS")
        self.assertEqual(report.status_label, "Ativos")
        self.assertEqual(report.counts, [["Ativos", 1]])
        self.assertRedirects(self.save_preview(token), self.detail_url(report.pk))
        self.assertEqual(AdministrativeReport.objects.count(), 1)

        newer_user = get_user_model().objects.create_user(
            email="newer@example.test", date_joined=self.user.date_joined
        )
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        self.assertEqual(self.get_preview().context["report_total"], 2)
        with patch("bidxchange.views.system_admin.get_report_counts") as live_counts:
            detail = self.client.get(self.detail_url(report.pk))
        live_counts.assert_not_called()
        self.assertEqual(detail.context["report"].counts, [["Ativos", 1]])
        self.assertContains(detail, "25/04/2026")
        self.assertContains(detail, "Ativos")
        self.assertNotContains(detail, newer_user.email)

    def test_unsaved_preview_expires_and_saved_empty_result_remains_available(self):
        token_time = time()
        with patch("django.core.signing.time.time", return_value=token_time):
            preview = self.get_preview(situacao="INATIVOS")
            self.assertEqual(preview.context["report_counts"], (("Inativos", 0),))
            token = preview.context["preview_token"]
            self.assertEqual(self.save_preview(token).status_code, 302)

        report = AdministrativeReport.objects.get()
        with patch(
            "django.core.signing.time.time",
            return_value=token_time + REPORT_PREVIEW_MAX_AGE + 1,
        ):
            self.assertEqual(self.save_preview(token).status_code, 400)
            self.client.force_login(self.other_staff)
            self.assertContains(self.client.get(self.history_url), "Usuários")
            detail = self.client.get(self.detail_url(report.pk))

        self.assertContains(detail, "Nenhum registro corresponde aos filtros")
        self.assertNotContains(detail, "Salvar no histórico")
        self.assertEqual(detail.context["report"].total, 0)

    def test_save_rejects_modified_token_and_token_from_another_staff_account(self):
        token = self.get_preview().context["preview_token"]
        response = self.save_preview("x" + token)
        self.assertContains(response, "Gere o relatório novamente", status_code=400)

        self.client.force_login(self.other_staff)
        self.assertEqual(self.save_preview(token).status_code, 403)
        self.assertFalse(AdministrativeReport.objects.exists())

    def test_preview_reads_without_saving_and_save_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        preview = self.get_preview(client)
        token = preview.context["preview_token"]
        self.assertContains(preview, 'name="csrfmiddlewaretoken"')
        self.assertFalse(AdministrativeReport.objects.exists())
        self.assertEqual(
            client.post(self.reports_url, {"preview_token": token}).status_code, 403
        )
        self.assertFalse(AdministrativeReport.objects.exists())
        self.assertEqual(
            client.post(
                self.reports_url,
                {
                    "preview_token": token,
                    "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
                },
            ).status_code,
            302,
        )

    def test_history_detail_and_save_follow_the_staff_gate(self):
        token = self.get_preview().context["preview_token"]
        self.save_preview(token)
        detail_url = self.detail_url(AdministrativeReport.objects.get().pk)

        self.client.logout()
        self.assertEqual(self.client.get(self.history_url).status_code, 302)
        self.assertEqual(self.client.get(detail_url).status_code, 302)
        self.assertEqual(self.save_preview(token).status_code, 302)

        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.history_url).status_code, 403)
        self.assertEqual(self.client.get(detail_url).status_code, 403)
        self.assertEqual(self.save_preview(token).status_code, 403)

        self.client.force_login(self.other_staff)
        self.assertEqual(self.client.get(detail_url).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url(uuid4())).status_code, 404)

    def test_history_filters_subjects_and_paginates_newest_first(self):
        generated_at = datetime(2026, 4, 25, 18, 7, tzinfo=UTC)
        self.assertContains(
            self.client.get(self.history_url), "Nenhum relatório foi salvo"
        )
        reports = AdministrativeReport.objects.bulk_create(
            [
                AdministrativeReport(
                    generated_at=generated_at + timedelta(seconds=index),
                    subject="usuarios",
                    subject_label="Usuários",
                    status_label="Todas",
                    counts=[["Ativos", index]],
                )
                for index in range(PAGE_SIZE + 1)
            ]
        )
        self.assertContains(
            self.client.get(self.history_url, {"assunto": "propostas"}),
            "Nenhum relatório salvo para este assunto",
        )
        first = self.client.get(self.history_url, {"assunto": "usuarios"})
        self.assertEqual(len(first.context["page_obj"]), PAGE_SIZE)
        self.assertEqual(first.context["page_obj"][0], reports[-1])
        self.assertContains(first, "?assunto=usuarios&amp;page=2")
        second = self.client.get(self.history_url, {"assunto": "usuarios", "page": 2})
        self.assertEqual(list(second.context["page_obj"]), [reports[0]])
