from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from bidxchange.models import SupportRequest, SupportRequestAttachment
from bidxchange.tests.core.test_category_requests import SupportTestBase

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


class SupportAttachmentTests(SupportTestBase):
    def open_ticket(self, attachment=None, user=None):
        self.client.force_login(user or self.institution_user)
        data = {
            "subject": "Erro ao publicar cotação",
            "description": "A tela mostra uma mensagem de erro.",
            "response_email": "compras@example.com",
        }
        if attachment is not None:
            data["attachment"] = attachment
        return self.client.post(reverse("institution:support"), data)

    def test_ticket_without_attachment_still_works(self):
        response = self.open_ticket()

        self.assertRedirects(response, reverse("institution:support"))
        ticket = SupportRequest.objects.get()
        self.assertFalse(
            SupportRequestAttachment.objects.filter(support_request=ticket).exists()
        )

    def test_ticket_with_valid_attachment_is_stored_and_listed(self):
        response = self.open_ticket(
            SimpleUploadedFile("erro.pdf", PDF_BYTES, "application/pdf")
        )

        self.assertRedirects(response, reverse("institution:support"))
        attachment = SupportRequestAttachment.objects.get()
        self.assertEqual(attachment.file_name, "erro.pdf")
        self.assertEqual(attachment.content_type, "application/pdf")
        self.assertEqual(bytes(attachment.content), PDF_BYTES)
        page = self.client.get(reverse("institution:support"))
        self.assertContains(
            page,
            reverse("core:support-attachment", args=[attachment.support_request_id]),
        )

    def test_invalid_attachments_are_rejected_with_clear_message(self):
        cases = (
            (
                SimpleUploadedFile("script.exe", b"MZ", "application/octet-stream"),
                "Tipo de arquivo não aceito",
            ),
            (
                SimpleUploadedFile("falso.pdf", b"nao e pdf", "application/pdf"),
                "não corresponde à extensão",
            ),
            (
                SimpleUploadedFile(
                    "grande.pdf", b"%PDF-" + b"0" * (2 * 1024 * 1024), "application/pdf"
                ),
                "no máximo 2 MB",
            ),
        )
        for upload, message in cases:
            with self.subTest(upload=upload.name):
                response = self.open_ticket(upload)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, message)
        self.assertFalse(SupportRequest.objects.exists())

    def test_download_respects_permissions(self):
        self.open_ticket(SimpleUploadedFile("log.txt", b"linha 1\n", "text/plain"))
        url = reverse("core:support-attachment", args=[SupportRequest.objects.get().pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"linha 1\n")
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

        self.client.force_login(self.supplier_user)
        self.assertEqual(self.client.get(url).status_code, 404)

        self.client.force_login(self.staff_user)
        self.assertEqual(self.client.get(url).status_code, 200)
        admin_page = self.client.get(reverse("core:admin-support"))
        self.assertContains(admin_page, url)

        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_supplier_form_accepts_attachment(self):
        self.client.force_login(self.supplier_user)
        response = self.client.post(
            reverse("supplier:support"),
            {
                "kind": SupportRequest.Kind.GENERAL,
                "subject": "Dúvida",
                "description": "Segue imagem.",
                "response_email": "fornecedor@example.com",
                "attachment": SimpleUploadedFile(
                    "tela.png", b"\x89PNG\r\n\x1a\n0000", "image/png"
                ),
            },
        )

        self.assertRedirects(response, reverse("supplier:support"))
        self.assertEqual(
            SupportRequestAttachment.objects.get().content_type, "image/png"
        )
