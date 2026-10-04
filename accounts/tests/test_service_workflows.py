from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.utils import timezone

from accounts.dtos import OrganizationRegistrationDTO
from accounts.forms import InvitationSignupForm, OrganizationSignupForm
from accounts.models import (
    EmailVerificationToken,
    Organization,
    OrganizationEmailVerificationToken,
    OrganizationMembership,
    TeamInvitation,
)
from accounts.services.invitations import accept_team_invitation
from accounts.services.registration import register_organization
from accounts.services.tokens import digest_token
from accounts.services.verification import (
    confirm_account_email,
    confirm_organization_email,
    find_pending_user_by_email,
    send_account_email_verification,
)
from bidxchange.models import AuditEvent
from bidxchange.services.audit import record_audit


class RegistrationServiceTests(TestCase):
    def validated_registration(self):
        form = OrganizationSignupForm(
            organization_kind=Organization.Kind.INSTITUTION,
            data={
                "full_name": "Ana Martins",
                "email": "ANA@EXAMPLE.COM",
                "legal_name": "Escola Teste",
                "trade_name": "Escola",
                "cnpj": "04.252.011/0001-10",
                "phone": "+5511999999999",
                "postal_code": "01001-000",
                "street": "Praça da Sé",
                "number": "10",
                "complement": "",
                "district": "Sé",
                "city": "São Paulo",
                "state": "SP",
                "password1": "Senha-Segura-Cadastro-2026!",
                "password2": "Senha-Segura-Cadastro-2026!",
                "terms_accepted": "on",
            },
        )
        self.assertTrue(form.is_valid(), form.errors)
        return {
            "user_data": form.cleaned_data,
            "organization_kind": Organization.Kind.INSTITUTION,
            "registration": OrganizationRegistrationDTO.from_cleaned_data(
                form.cleaned_data
            ),
        }

    def test_registration_keeps_validated_password_and_pending_owner(self):
        user = register_organization(**self.validated_registration())

        self.assertEqual(user.email, "ana@example.com")
        self.assertTrue(user.check_password("Senha-Segura-Cadastro-2026!"))
        self.assertFalse(user.is_active)
        self.assertIsNone(user.email_verified_at)
        membership = OrganizationMembership.objects.get(user=user)
        self.assertEqual(membership.role, OrganizationMembership.Role.OWNER)
        self.assertEqual(membership.organization.cnpj, "04252011000110")
        self.assertTrue(AuditEvent.objects.filter(action="account.created").exists())

    def test_failure_after_audit_rolls_back_all_registration_records(self):
        data = self.validated_registration()

        def record_then_fail(**kwargs):
            record_audit(**kwargs)
            raise RuntimeError("Falha após registrar auditoria")

        with (
            patch(
                "accounts.services.registration.record_audit",
                side_effect=record_then_fail,
            ),
            self.assertRaises(RuntimeError),
        ):
            register_organization(**data)

        for model in (
            get_user_model(),
            Organization,
            OrganizationMembership,
            AuditEvent,
        ):
            with self.subTest(model=model.__name__):
                self.assertFalse(model.objects.exists())


class InvitationServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Teste",
            email="institution@example.com",
            cnpj="12345678000191",
        )
        cls.invited_user = get_user_model().objects.create_user(
            email="invited@example.com", full_name="Convidado"
        )
        cls.other_user = get_user_model().objects.create_user(
            email="other@example.com", full_name="Outro usuário"
        )

    def create_invitation(self, email="invited@example.com"):
        return TeamInvitation.objects.create(
            organization=self.organization,
            email=email,
            role=OrganizationMembership.Role.MEMBER,
            token_hash=digest_token("invitation-token"),
            sent_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=1),
        )

    def test_wrong_or_inactive_user_cannot_accept_invitation(self):
        invitation = self.create_invitation()
        for user in (self.other_user, None):
            with self.subTest(user=user), self.assertRaises(PermissionDenied):
                accept_team_invitation(
                    raw_token="invitation-token", authenticated_user=user
                )

        get_user_model().objects.filter(pk=self.invited_user.pk).update(is_active=False)
        # A instância autenticada ainda está ativa: o serviço deve reler o banco.
        self.assertTrue(self.invited_user.is_active)
        with self.assertRaises(PermissionDenied):
            accept_team_invitation(
                raw_token="invitation-token", authenticated_user=self.invited_user
            )

        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)
        self.assertFalse(OrganizationMembership.objects.exists())
        self.assertFalse(AuditEvent.objects.exists())

    def test_existing_user_accepts_once(self):
        invitation = self.create_invitation()
        acceptance = accept_team_invitation(
            raw_token="invitation-token", authenticated_user=self.invited_user
        )
        self.assertFalse(acceptance.created_user)
        self.assertEqual(acceptance.user.pk, self.invited_user.pk)
        self.assertIsNone(
            accept_team_invitation(
                raw_token="invitation-token", authenticated_user=self.invited_user
            )
        )
        invitation.refresh_from_db()
        self.assertEqual(invitation.accepted_by, self.invited_user)
        self.assertEqual(OrganizationMembership.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_new_user_keeps_password_validated_by_invitation_form(self):
        self.create_invitation(email="new@example.com")
        form = InvitationSignupForm(
            {
                "full_name": "Novo membro",
                "password1": "Senha-Segura-Convite-2026!",
                "password2": "Senha-Segura-Convite-2026!",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        acceptance = accept_team_invitation(
            raw_token="invitation-token",
            authenticated_user=None,
            new_user_data=form.cleaned_data,
        )
        self.assertTrue(acceptance.created_user)
        self.assertEqual(acceptance.user.email, "new@example.com")
        self.assertTrue(acceptance.user.is_active)
        self.assertIsNotNone(acceptance.user.email_verified_at)
        self.assertTrue(acceptance.user.check_password("Senha-Segura-Convite-2026!"))


class VerificationServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="pending@example.com", full_name="Conta pendente", is_active=False
        )

    def account_token(self):
        return EmailVerificationToken.objects.create(
            user=self.user,
            token_hash=digest_token("confirmation-token"),
            expires_at=timezone.now() + timedelta(hours=1),
        )

    def test_account_token_is_consumed_once(self):
        token = self.account_token()
        user = confirm_account_email(raw_token="confirmation-token")
        self.assertEqual(user.pk, self.user.pk)
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)
        token.refresh_from_db()
        self.assertIsNotNone(token.used_at)
        self.assertIsNone(confirm_account_email(raw_token="confirmation-token"))
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_account_confirmation_failure_keeps_token_and_user_pending(self):
        token = self.account_token()
        with (
            patch(
                "accounts.services.verification.record_audit",
                side_effect=RuntimeError("Falha na auditoria"),
            ),
            self.assertRaises(RuntimeError),
        ):
            confirm_account_email(raw_token="confirmation-token")
        token.refresh_from_db()
        self.user.refresh_from_db()
        self.assertIsNone(token.used_at)
        self.assertFalse(self.user.is_active)
        self.assertIsNone(self.user.email_verified_at)

    def test_verified_suspended_user_is_not_a_pending_registration(self):
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=["email_verified_at"])

        self.assertIsNone(find_pending_user_by_email(self.user.email))

    def test_verified_suspended_user_cannot_receive_new_confirmation(self):
        token = self.account_token()
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=["email_verified_at"])

        with patch("accounts.services.verification.send_templated_email") as send:
            sent = send_account_email_verification(
                user=self.user,
                site_origin="https://example.com",
            )

        self.assertFalse(sent)
        send.assert_not_called()
        token.refresh_from_db()
        self.assertIsNotNone(token.used_at)
        self.assertEqual(EmailVerificationToken.objects.count(), 1)

    def test_expired_account_token_cannot_be_consumed(self):
        token = EmailVerificationToken.objects.create(
            user=self.user,
            token_hash=digest_token("expired-confirmation-token"),
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        self.assertIsNone(confirm_account_email(raw_token="expired-confirmation-token"))

        self.user.refresh_from_db()
        token.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertIsNone(self.user.email_verified_at)
        self.assertIsNone(token.used_at)
        self.assertFalse(AuditEvent.objects.exists())

    def test_suspension_between_issuance_and_consumption_revokes_tokens(self):
        token = self.account_token()
        second_token = EmailVerificationToken.objects.create(
            user=self.user,
            token_hash=digest_token("second-confirmation-token"),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        get_user_model().objects.filter(pk=self.user.pk).update(
            is_active=False,
            email_verified_at=timezone.now(),
        )

        self.assertIsNone(confirm_account_email(raw_token="confirmation-token"))

        self.user.refresh_from_db()
        token.refresh_from_db()
        second_token.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertIsNotNone(self.user.email_verified_at)
        self.assertIsNotNone(token.used_at)
        self.assertIsNotNone(second_token.used_at)
        self.assertFalse(AuditEvent.objects.exists())

    def test_organization_token_without_requester_is_consumed_once(self):
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Teste",
            email="old@example.com",
            cnpj="12345678000191",
        )
        token = OrganizationEmailVerificationToken.objects.create(
            organization=organization,
            requested_by=None,
            email="new@example.com",
            token_hash=digest_token("organization-token"),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        confirmed = confirm_organization_email(raw_token="organization-token")
        self.assertEqual(confirmed.email, "new@example.com")
        self.assertTrue(confirmed.is_verified)
        token.refresh_from_db()
        self.assertIsNotNone(token.used_at)
        self.assertIsNone(confirm_organization_email(raw_token="organization-token"))
        self.assertEqual(AuditEvent.objects.count(), 1)
