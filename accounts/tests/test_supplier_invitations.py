import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import connections
from django.db.models import QuerySet
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import (
    EmailOutbox,
    Organization,
    OrganizationMembership,
    SupplierInvitation,
)
from accounts.services.supplier_invitations import send_supplier_invitation
from accounts.services.tokens import digest_token
from accounts.tests import test_signup
from accounts.tests.mixins import ImmediateEmailDeliveryMixin
from bidxchange.models import AuditEvent

INVITE_LINK = re.compile(r"http://testserver(/conta/convites/fornecedor/([^\s/]+)/)")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SupplierInvitationTests(ImmediateEmailDeliveryMixin, TestCase):
    def setUp(self):
        super().setUp()
        User = get_user_model()
        self.owner = User.objects.create_user(
            email="owner@escola.com", full_name="Owner", password="test-password"
        )
        self.requester = User.objects.create_user(
            email="requester@escola.com", full_name="Req", password="test-password"
        )
        self.member = User.objects.create_user(
            email="member@escola.com", full_name="Member", password="test-password"
        )
        self.supplier_owner = User.objects.create_user(
            email="owner@fornecedor.com", full_name="Sup", password="test-password"
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Convite",
            cnpj="12345678000190",
            email="escola@example.com",
            address="Rua A, 1",
        )
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Existente",
            cnpj="12345678000191",
            email="fornecedor-existente@example.com",
            address="Rua B, 2",
        )
        for user, role, organization in (
            (self.owner, "OWNER", self.institution),
            (self.requester, "REQUESTER", self.institution),
            (self.member, "MEMBER", self.institution),
            (self.supplier_owner, "OWNER", supplier),
        ):
            OrganizationMembership.objects.create(
                organization=organization, user=user, role=role
            )
        self.url = reverse("institution:supplier-invitation")

    def invite(self, user=None, email="novo@fornecedor.com"):
        self.client.force_login(user or self.requester)
        return self.client.post(self.url, {"email": email})

    def invitation_path(self):
        return INVITE_LINK.search(mail.outbox[-1].body).group(1)

    def test_authorized_member_sends_signed_expiring_invitation(self):
        response = self.invite(email="Novo@Fornecedor.com")

        self.assertRedirects(response, self.url)
        invitation = SupplierInvitation.objects.get()
        self.assertEqual(invitation.email, "novo@fornecedor.com")
        self.assertEqual(invitation.organization, self.institution)
        self.assertGreater(invitation.expires_at, timezone.now() + timedelta(days=6))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["novo@fornecedor.com"])
        token = INVITE_LINK.search(mail.outbox[0].body).group(2)
        self.assertEqual(invitation.token_hash, digest_token(token))
        self.assertNotIn(token, invitation.token_hash)
        self.assertTrue(
            EmailOutbox.objects.filter(recipient="novo@fornecedor.com").exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                action="supplier.invitation_sent",
                actor=self.requester,
                target_id=str(invitation.pk),
            ).exists()
        )

    def test_owner_can_invite_and_resend_rotates_token(self):
        self.invite(self.owner)
        first_path = self.invitation_path()
        self.invite(self.owner)

        self.assertEqual(SupplierInvitation.objects.count(), 1)
        self.assertEqual(self.client.get(first_path).status_code, 404)
        self.assertTrue(
            AuditEvent.objects.filter(action="supplier.invitation_resent").exists()
        )

    def test_member_without_permission_is_denied(self):
        self.client.force_login(self.member)

        self.assertEqual(self.client.get(self.url).status_code, 403)
        response = self.client.post(self.url, {"email": "x@fornecedor.com"})

        self.assertEqual(response.status_code, 403)
        self.assertFalse(SupplierInvitation.objects.exists())

    def test_supplier_workspace_and_anonymous_cannot_invite(self):
        self.client.force_login(self.supplier_owner)
        self.assertNotEqual(self.client.get(self.url).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertFalse(SupplierInvitation.objects.exists())

    def test_institution_navigation_links_to_invitation_for_authorized_roles(self):
        favorites = reverse("institution:favorites")
        self.client.force_login(self.requester)
        self.assertContains(self.client.get(favorites), f'href="{self.url}"')
        page = self.client.get(self.url)
        self.assertContains(page, "Navegação da instituição de ensino")
        self.assertContains(page, 'aria-current="page">Convidar fornecedor')
        self.client.force_login(self.member)
        self.assertNotContains(self.client.get(favorites), f'href="{self.url}"')

    def test_invalid_email_is_rejected(self):
        response = self.invite(email="nao-e-email")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["email"])
        self.assertFalse(SupplierInvitation.objects.exists())

    @override_settings(SUPPLIER_INVITATION_RATE_LIMIT=2)
    def test_rate_limit_blocks_excess_invitations(self):
        self.invite(email="a@fornecedor.com")
        self.invite(email="b@fornecedor.com")
        response = self.invite(email="c@fornecedor.com")

        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Limite de convites atingido", status_code=429)
        self.assertEqual(SupplierInvitation.objects.count(), 2)
        self.assertEqual(len(mail.outbox), 2)

    def test_link_prefills_supplier_signup_and_marks_invitation_used(self):
        self.invite()
        path = self.invitation_path()
        self.client.logout()

        response = self.client.get(path)
        self.assertRedirects(response, reverse("accounts:signup-supplier"))
        signup = self.client.get(reverse("accounts:signup-supplier"))
        self.assertEqual(signup.context["form"].initial["email"], "novo@fornecedor.com")
        self.assertContains(signup, "data-supplier-invitation")
        self.assertContains(signup, "Escola Convite convidou você.")
        self.assertEqual(list(signup.context["messages"]), [])

        data = test_signup.SignupFlowTests.signup_data(email="novo@fornecedor.com")
        data["has_other_supplier_category"] = "on"
        result = self.client.post(
            reverse("accounts:signup-supplier"),
            data,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(result.status_code, 201)
        invitation = SupplierInvitation.objects.get()
        user = get_user_model().objects.get(email="novo@fornecedor.com")
        self.assertEqual(invitation.accepted_by, user)
        self.assertIsNotNone(invitation.accepted_at)
        self.assertTrue(
            AuditEvent.objects.filter(
                action="supplier.invitation_accepted", actor=user
            ).exists()
        )
        self.assertNotIn("supplier_invitation_token", self.client.session)

        used = self.client.get(path)
        self.assertEqual(used.status_code, 410)
        self.assertContains(used, "já foi utilizado", status_code=410)

    def test_expired_invitation_is_rejected(self):
        self.invite()
        path = self.invitation_path()
        SupplierInvitation.objects.update(expires_at=timezone.now())
        self.client.logout()

        response = self.client.get(path)

        self.assertEqual(response.status_code, 410)
        self.assertContains(response, "expirou", status_code=410)
        self.assertNotIn("supplier_invitation_token", self.client.session)

    def test_unknown_token_is_invalid(self):
        response = self.client.get(
            reverse(
                "accounts:supplier-invitation-accept", kwargs={"token": "inexistente"}
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "inválido", status_code=404)

    def test_expired_session_token_does_not_prefill_or_accept(self):
        self.invite()
        path = self.invitation_path()
        self.client.logout()
        self.client.get(path)
        SupplierInvitation.objects.update(expires_at=timezone.now())

        signup = self.client.get(reverse("accounts:signup-supplier"))

        self.assertNotIn("email", signup.context["form"].initial)
        self.assertIsNone(signup.context["supplier_invitation"])


@override_settings(EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend")
class ConcurrentSupplierInvitationTests(TransactionTestCase):
    def test_concurrent_first_sends_share_the_pending_invitation(self):
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Convites",
            cnpj="12345678000190",
            email="escola@example.test",
        )
        actor = get_user_model().objects.create_user(email="owner@example.test")
        barrier = Barrier(2)
        create = QuerySet.create

        def create_after_both_reads(queryset, **kwargs):
            if queryset.model is SupplierInvitation:
                barrier.wait(timeout=15)
            return create(queryset, **kwargs)

        def send(email):
            try:
                return send_supplier_invitation(
                    site_origin="https://example.test",
                    organization=organization,
                    email=email,
                    invited_by=actor,
                )
            finally:
                connections.close_all()

        with (
            patch.object(QuerySet, "create", create_after_both_reads),
            ThreadPoolExecutor(max_workers=2) as workers,
        ):
            invitations = list(
                workers.map(
                    send, ["Fornecedor@example.test", "fornecedor@example.test"]
                )
            )

        invitation = SupplierInvitation.objects.get()
        self.assertEqual(invitation.email, "fornecedor@example.test")
        self.assertEqual(
            [item.pk for item in invitations], [invitation.pk, invitation.pk]
        )
        self.assertEqual(
            EmailOutbox.objects.filter(recipient=invitation.email).count(), 2
        )
        self.assertCountEqual(
            AuditEvent.objects.filter(target_id=str(invitation.pk)).values_list(
                "action", flat=True
            ),
            ["supplier.invitation_sent", "supplier.invitation_resent"],
        )
