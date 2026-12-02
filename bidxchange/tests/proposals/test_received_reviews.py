"""RF17: o fornecedor consulta as avaliações recebidas pela organização ativa."""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bidxchange.models import Proposal, Quote, SupplierReview
from bidxchange.tests.requirements_fixtures import RequirementScenarioMixin


class ReceivedReviewsTests(RequirementScenarioMixin, TestCase):
    def setUp(self):
        self.build_scenario()
        self.url = reverse("supplier:ratings")

    def review(self, supplier, supplier_user, title, rating, comment=""):
        quote = self.make_quote(self.institution, title)
        winner = self.make_proposal(
            quote, supplier, supplier_user, status=Proposal.Status.SELECTED
        )
        quote.status = Quote.Status.CLOSED_WITH_WINNER
        quote.winning_proposal = winner
        quote.closed_at = timezone.now()
        quote.save()
        return SupplierReview.objects.create(
            quote=quote,
            supplier=supplier,
            evaluator=self.approver,
            rating=rating,
            comment=comment,
        )

    def test_lists_reviews_of_the_active_supplier_with_summary(self):
        self.review(
            self.supplier, self.supplier_user, "Cadernos 2026", 5, "Entrega no prazo."
        )
        self.review(self.supplier, self.supplier_user, "Toner da secretaria", 2)
        self.client.force_login(self.supplier_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cadernos 2026")
        self.assertContains(response, "Entrega no prazo.")
        self.assertContains(response, "5 de 5")
        self.assertContains(response, "2 de 5")
        self.assertContains(response, "A instituição não deixou comentário.")
        self.assertContains(response, str(self.institution))
        self.assertEqual(response.context["review_summary"]["total"], 2)
        self.assertEqual(response.context["review_summary"]["average"], 3.5)
        self.assertContains(response, reverse("supplier:ratings"))

    def test_empty_state_when_no_review_was_received(self):
        self.client.force_login(self.supplier_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nenhuma avaliação recebida")
        self.assertNotContains(response, "Nota média")

    def test_other_supplier_does_not_see_reviews_of_another_organization(self):
        self.review(
            self.supplier, self.supplier_user, "Cadernos 2026", 4, "Comentário sigiloso"
        )
        self.client.force_login(self.other_supplier_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Cadernos 2026")
        self.assertNotContains(response, "Comentário sigiloso")
        self.assertContains(response, "Nenhuma avaliação recebida")

    def test_institution_members_cannot_open_the_supplier_page(self):
        self.client.force_login(self.approver)

        response = self.client.get(self.url)

        self.assertNotEqual(response.status_code, 200)
