import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    AuditEvent,
    Category,
    Conversation,
    InternalPoll,
    Message,
    Notification,
    PollVote,
    Proposal,
    Quote,
)


class MarketplaceFlowTests(TestCase):
    def setUp(self):
        self.institution_user = get_user_model().objects.create_user(
            email="institution-owner@example.com",
            full_name="Institution Owner",
            password="Strong-Local-Password-2026!",
        )
        self.supplier_user = get_user_model().objects.create_user(
            email="supplier-owner@example.com",
            full_name="Supplier Owner",
            password="Strong-Local-Password-2026!",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Fluxo",
            cnpj="11222333000181",
            email="institution-flow@example.com",
            address="Rua Instituição, 1",
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Fluxo",
            cnpj="45985433000106",
            email="supplier-flow@example.com",
            address="Rua Fornecedor, 2",
        )
        OrganizationMembership.objects.create(
            organization=self.institution,
            user=self.institution_user,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=self.supplier_user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.category = Category.objects.create(
            name="Categoria Fluxo",
            slug="categoria-fluxo",
        )

    def test_quote_validation_feedback_is_associated_with_its_field(self):
        self.client.force_login(self.institution_user)

        response = self.client.post(
            reverse("institution:quote-create"),
            {
                "title": "Cotação com validação",
                "category": str(self.category.pk),
                "description": "Itens para validar o layout.",
                "quantity": "10",
                "unit": "unidades",
                "urgency": Quote.Urgency.NORMAL,
                "closes_at": "2020-01-01T10:00",
                "delivery_deadline": "2019-12-31",
                "action": "publish",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="id_closes_at_errors"')
        self.assertContains(
            response, 'aria-describedby="id_closes_at_helptext id_closes_at_errors"'
        )
        self.assertContains(response, 'data-field-error-for="id_closes_at"')

    def test_quote_detail_prefers_eligible_offer_over_lower_price(self):
        now = timezone.localtime()
        self.client.force_login(self.institution_user)
        quote_response = self.client.post(
            reverse("institution:quote-create"),
            {
                "title": "Cotação de componentes",
                "category": str(self.category.pk),
                "description": "Componentes para laboratório.",
                "quantity": "5",
                "unit": "kits",
                "urgency": Quote.Urgency.NORMAL,
                "closes_at": (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
                "delivery_deadline": (now + timedelta(days=8)).strftime("%Y-%m-%d"),
                "action": "publish",
            },
        )
        quote = Quote.objects.get(title="Cotação de componentes")
        self.assertRedirects(
            quote_response,
            reverse("institution:quote-detail", kwargs={"quote_id": quote.pk}),
        )

        second_supplier_user = get_user_model().objects.create_user(
            email="supplier-second@example.com",
            full_name="Supplier Second",
            password="Strong-Local-Password-2026!",
        )
        second_supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Segundo",
            cnpj="12034196000131",
            email="supplier-second@example.com",
            address="Rua Fornecedor, 99",
        )
        OrganizationMembership.objects.create(
            organization=second_supplier,
            user=second_supplier_user,
            role=OrganizationMembership.Role.OWNER,
        )

        self.client.force_login(self.supplier_user)
        self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": quote.pk}),
            {
                "amount": "100.00",
                "delivery_date": (now + timedelta(days=6)).strftime("%Y-%m-%d"),
                "payment_terms": "30 dias",
                "brand": "Prestígio",
                "notes": "Entrega rápida.",
                "issues_tax_document": "on",
            },
        )

        self.client.force_login(second_supplier_user)
        self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": quote.pk}),
            {
                "amount": "99.00",
                "delivery_date": (now + timedelta(days=6)).strftime("%Y-%m-%d"),
                "payment_terms": "30 dias",
                "brand": "Custo Baixo",
                "notes": "Sem emissão fiscal.",
            },
        )

        self.client.force_login(self.institution_user)
        response = self.client.get(
            reverse("institution:quote-detail", kwargs={"quote_id": quote.pk})
        )
        self.assertContains(response, "R$ 100,00")
        self.assertNotContains(response, "R$ 99,00")

        self.client.force_login(self.supplier_user)
        supplier_response = self.client.get(
            reverse("supplier:quote-detail", kwargs={"quote_id": quote.pk})
        )
        self.assertContains(supplier_response, "R$ 100,00")
        self.assertNotContains(supplier_response, "R$ 99,00")

    def test_quote_proposal_selection_and_chat_flow(self):
        now = timezone.localtime()
        self.client.force_login(self.institution_user)
        quote_response = self.client.post(
            reverse("institution:quote-create"),
            {
                "title": "Equipamentos de rede",
                "category": str(self.category.pk),
                "description": "Switches gerenciáveis com garantia.",
                "quantity": "10",
                "unit": "unidades",
                "urgency": Quote.Urgency.NORMAL,
                "closes_at": (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
                "delivery_deadline": (now + timedelta(days=10)).strftime("%Y-%m-%d"),
                "action": "publish",
            },
        )
        quote = Quote.objects.get(title="Equipamentos de rede")
        self.assertRedirects(
            quote_response,
            reverse("institution:quote-detail", kwargs={"quote_id": quote.pk}),
        )
        self.assertEqual(quote.status, Quote.Status.OPEN)

        self.client.force_login(self.supplier_user)
        proposal_response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": quote.pk}),
            {
                "amount": "14990.00",
                "delivery_date": (now + timedelta(days=9)).strftime("%Y-%m-%d"),
                "payment_terms": "30 dias",
                "brand": "Rede Segura",
                "notes": "Frete e instalação inclusos.",
                "issues_tax_document": "on",
            },
        )
        proposal = Proposal.objects.get(quote=quote, supplier=self.supplier)
        self.assertRedirects(
            proposal_response,
            reverse("supplier:proposal-detail", kwargs={"proposal_id": proposal.pk}),
        )

        self.client.force_login(self.institution_user)
        compare_response = self.client.get(
            reverse("institution:proposal-compare", kwargs={"quote_id": quote.pk})
        )
        self.assertContains(compare_response, "Fornecedor Fluxo")

        membership = OrganizationMembership.objects.get(
            organization=self.institution,
            user=self.institution_user,
        )
        poll_response = self.client.post(
            reverse("institution:poll-create", kwargs={"quote_id": quote.pk}),
            {
                "title": "Escolha técnica",
                "description": "Validação interna da proposta.",
                "closes_at": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                "participants": [str(membership.pk)],
            },
        )
        poll = InternalPoll.objects.get(quote=quote)
        self.assertRedirects(
            poll_response,
            reverse("institution:poll-detail", kwargs={"poll_id": poll.pk}),
        )
        option = poll.options.get(proposal=proposal)
        vote_response = self.client.post(
            reverse("institution:poll-detail", kwargs={"poll_id": poll.pk}),
            {"option": str(option.pk)},
        )
        self.assertRedirects(
            vote_response,
            reverse("institution:poll-detail", kwargs={"poll_id": poll.pk}),
        )
        self.assertTrue(PollVote.objects.filter(option=option).exists())

        unconfirmed_response = self.client.post(
            reverse("institution:proposal-select", kwargs={"proposal_id": proposal.pk})
        )
        self.assertRedirects(
            unconfirmed_response,
            reverse("institution:proposal-compare", kwargs={"quote_id": quote.pk}),
        )
        quote.refresh_from_db()
        proposal.refresh_from_db()
        self.assertIsNone(quote.winning_proposal)
        self.assertEqual(proposal.status, Proposal.Status.ACTIVE)

        select_response = self.client.post(
            reverse("institution:proposal-select", kwargs={"proposal_id": proposal.pk}),
            {
                "confirm_selection": "1",
                "decision_context": json.dumps(
                    {
                        "version": 2,
                        "weights": {"invoice": 3, "price": 2, "delivery": 1},
                        "constraints": {
                            "invoice_required": True,
                            "max_amount": "15000.00",
                            "delivery_by": (now + timedelta(days=10)).strftime(
                                "%Y-%m-%d"
                            ),
                        },
                    }
                ),
            },
        )
        conversation = Conversation.objects.get(proposal=proposal)
        self.assertRedirects(
            select_response,
            reverse(
                "institution:chat-thread",
                kwargs={"conversation_id": conversation.pk},
            ),
        )
        quote.refresh_from_db()
        proposal.refresh_from_db()
        self.assertEqual(quote.winning_proposal, proposal)
        self.assertEqual(proposal.status, Proposal.Status.SELECTED)
        selection_event = AuditEvent.objects.get(
            action="proposal.selected",
            target_id=str(proposal.pk),
        )
        snapshot = selection_event.metadata["decision_snapshot"]
        self.assertEqual(snapshot["algorithm"], "weighted_comparison_v2")
        self.assertEqual(snapshot["scope"], "personal_analysis")
        self.assertEqual(snapshot["selected_proposal_id"], str(proposal.pk))
        self.assertEqual(snapshot["selected_position"], 1)
        self.assertEqual(snapshot["criteria"]["weights"]["invoice"], 3)
        self.assertEqual(snapshot["criteria"]["constraints"]["max_amount"], "15000.00")

        self.client.force_login(self.supplier_user)
        message_response = self.client.post(
            reverse(
                "supplier:chat-thread", kwargs={"conversation_id": conversation.pk}
            ),
            {"content": "Confirmamos o início da negociação."},
        )
        self.assertRedirects(
            message_response,
            reverse(
                "supplier:chat-thread", kwargs={"conversation_id": conversation.pk}
            ),
        )
        self.assertTrue(
            Message.objects.filter(
                conversation=conversation,
                sender=self.supplier_user,
            ).exists()
        )
        notification = Notification.objects.get(
            recipient=self.institution_user,
            kind="message.sent",
        )
        self.assertEqual(
            notification.target_url,
            reverse(
                "institution:chat-thread",
                kwargs={"conversation_id": conversation.pk},
            ),
        )
