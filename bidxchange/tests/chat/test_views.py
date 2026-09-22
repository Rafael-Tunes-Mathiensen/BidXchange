from datetime import timedelta

from django.contrib.auth import get_user_model
from django.http import Http404
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    AuditEvent,
    Category,
    Conversation,
    Message,
    Notification,
    Proposal,
    Quote,
)
from bidxchange.selectors.chat import (
    CONVERSATION_PAGE_SIZE,
    MESSAGE_PAGE_SIZE,
    conversations_for,
    cursor_for,
    messages_for,
)
from bidxchange.views.chat import ThreadView


class ChatViewTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.institution_user = user_model.objects.create_user(
            email="escola-chat@example.com",
            full_name="Escola Chat",
            password="Senha-Segura-Chat-2026!",
        )
        self.supplier_user = user_model.objects.create_user(
            email="fornecedor-chat@example.com",
            full_name="Fornecedor Chat",
            password="Senha-Segura-Chat-2026!",
        )
        self.outsider = user_model.objects.create_user(
            email="externo-chat@example.com",
            full_name="Usuário Externo",
            password="Senha-Segura-Chat-2026!",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Chat Ltda",
            cnpj="11222333000181",
            email="escola-chat@example.com",
            address="Rua da Escola, 10",
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Chat Ltda",
            cnpj="44555666000102",
            email="fornecedor-chat@example.com",
            address="Rua do Fornecedor, 20",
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
        category = Category.objects.create(name="Chat", slug="chat")
        now = timezone.now()
        self.quote = Quote.objects.create(
            institution=self.institution,
            category=category,
            created_by=self.institution_user,
            title="Cotação com conversa",
            description="Itens para teste do chat.",
            quantity=1,
            unit="unidades",
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=1),
            delivery_deadline=(now + timedelta(days=2)).date(),
            status=Quote.Status.CLOSED_WITH_WINNER,
        )
        self.proposal = Proposal.objects.create(
            quote=self.quote,
            supplier=self.supplier,
            submitted_by=self.supplier_user,
            amount="100.00",
            delivery_date=(now + timedelta(days=2)).date(),
            payment_terms="30 dias",
            issues_tax_document=True,
            status=Proposal.Status.SELECTED,
        )
        self.quote.winning_proposal = self.proposal
        self.quote.save(update_fields=["winning_proposal", "updated_at"])
        self.conversation = Conversation.objects.create(
            proposal=self.proposal,
            opened_by=self.institution_user,
        )

    def test_sending_message_is_atomic_and_notifies_counterpart(self):
        self.client.force_login(self.institution_user)

        response = self.client.post(
            reverse(
                "institution:chat-thread",
                kwargs={"conversation_id": self.conversation.pk},
            ),
            {"content": "Podemos confirmar o prazo de entrega?"},
        )

        self.assertRedirects(
            response,
            reverse(
                "institution:chat-thread",
                kwargs={"conversation_id": self.conversation.pk},
            ),
        )
        self.assertEqual(
            Message.objects.filter(conversation=self.conversation).count(), 1
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.supplier_user,
                kind="message.sent",
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                actor=self.institution_user,
                action="message.sent",
            ).exists()
        )

    def test_unrelated_user_cannot_open_conversation(self):
        self.client.force_login(self.outsider)

        response = self.client.get(
            reverse(
                "institution:chat-thread",
                kwargs={"conversation_id": self.conversation.pk},
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_other_organization_cannot_open_conversation(self):
        user_model = get_user_model()
        other_user = user_model.objects.create_user(
            email="outra-escola-chat@example.com",
            full_name="Outra Escola Chat",
            password="Senha-Segura-Chat-2026!",
        )
        other_institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra Escola Chat Ltda",
            cnpj="66777888000199",
            email="outra-escola-chat@example.com",
            address="Rua da Outra Escola, 20",
        )
        OrganizationMembership.objects.create(
            organization=other_institution,
            user=other_user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(other_user)

        response = self.client.get(
            reverse(
                "institution:chat-thread",
                kwargs={"conversation_id": self.conversation.pk},
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_conversation_summaries_are_bounded_without_message_prefetch(self):
        proposals = [
            Proposal(
                quote=self.quote,
                supplier=self.supplier,
                submitted_by=self.supplier_user,
                amount=f"{index + 200}.00",
                delivery_date=self.proposal.delivery_date,
                payment_terms="30 dias",
                issues_tax_document=True,
                status=Proposal.Status.SELECTED,
            )
            for index in range(CONVERSATION_PAGE_SIZE + 1)
        ]
        Proposal.objects.bulk_create(proposals)
        Conversation.objects.bulk_create(
            [
                Conversation(proposal=proposal, opened_by=self.institution_user)
                for proposal in proposals
            ]
        )
        Message.objects.bulk_create(
            [
                Message(
                    conversation=self.conversation,
                    sender=self.institution_user,
                    content=f"Histórico {index}",
                )
                for index in range(MESSAGE_PAGE_SIZE * 3)
            ]
        )

        with self.assertNumQueries(1):
            conversations = list(conversations_for(self.institution))

        self.assertEqual(len(conversations), CONVERSATION_PAGE_SIZE + 1)
        self.assertTrue(
            all(
                not hasattr(conversation, "prefetched_messages")
                for conversation in conversations
            )
        )

    def test_message_cursor_has_no_gaps_or_duplicates_when_dates_tie(self):
        total_messages = MESSAGE_PAGE_SIZE * 3 + 1
        Message.objects.bulk_create(
            [
                Message(
                    conversation=self.conversation,
                    sender=self.institution_user,
                    content=f"Mensagem {index}",
                )
                for index in range(total_messages)
            ]
        )
        Message.objects.filter(conversation=self.conversation).update(
            created_at=timezone.now()
        )

        with self.assertNumQueries(1):
            first_page = list(messages_for(self.conversation))
        self.assertEqual(len(first_page), MESSAGE_PAGE_SIZE + 1)

        cursor = None
        received_ids = []
        while True:
            page = list(messages_for(self.conversation, cursor=cursor))
            has_more = len(page) > MESSAGE_PAGE_SIZE
            if has_more:
                page.pop()
            received_ids.extend(message.pk for message in page)
            if not has_more:
                break
            cursor = cursor_for(page[-1])

        expected_ids = list(
            Message.objects.filter(conversation=self.conversation)
            .order_by("-created_at", "-pk")
            .values_list("pk", flat=True)
        )
        self.assertEqual(received_ids, expected_ids)
        self.assertEqual(len(received_ids), total_messages)
        self.assertEqual(len(set(received_ids)), total_messages)

    def test_thread_view_without_active_membership_returns_not_found(self):
        request = RequestFactory().get("/")
        request.user = self.outsider
        request.session = {}
        view = ThreadView()
        view.request = request
        view.kwargs = {"conversation_id": self.conversation.pk}

        with self.assertRaises(Http404):
            view.get_conversation()

    def test_chat_template_loads_namespaced_stylesheet(self):
        self.client.force_login(self.supplier_user)

        response = self.client.get(reverse("supplier:chat-inbox"))

        self.assertContains(response, "/static/bidxchange/css/chat.css")
