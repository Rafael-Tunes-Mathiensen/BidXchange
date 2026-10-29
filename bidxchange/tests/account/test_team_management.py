import re
from datetime import timedelta
from unittest.mock import call, patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import (
    Organization,
    OrganizationEmailVerificationToken,
    OrganizationMembership,
    TeamInvitation,
)
from accounts.tests.mixins import ImmediateEmailDeliveryMixin
from bidxchange.models import (
    AuditEvent,
    Category,
    InternalPoll,
    Notification,
    PollOption,
    PollParticipant,
    PollVote,
    Quote,
)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class TeamManagementTests(ImmediateEmailDeliveryMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.owner = get_user_model().objects.create_user(
            email="owner@example.com", full_name="Owner", password="test-password"
        )
        self.member = get_user_model().objects.create_user(
            email="member@example.com", full_name="Member", password="test-password"
        )
        self.new_member = get_user_model().objects.create_user(
            email="new-member@example.com",
            full_name="New Member",
            password="test-password",
        )
        self.outsider = get_user_model().objects.create_user(
            email="outsider@example.com",
            full_name="Outsider",
            password="test-password",
        )
        self.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Principal",
            cnpj="12345678000190",
            email="principal@example.com",
            phone="+5511999999999",
            address="Rua Principal, 1",
        )
        self.other_organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra Escola",
            cnpj="12345678000191",
            email="outra@example.com",
            address="Rua Secundária, 2",
        )
        self.owner_membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.owner,
            role=OrganizationMembership.Role.OWNER,
        )
        self.member_membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.member,
            role=OrganizationMembership.Role.MEMBER,
        )
        self.other_membership = OrganizationMembership.objects.create(
            organization=self.other_organization,
            user=self.outsider,
            role=OrganizationMembership.Role.OWNER,
        )
        self.url = reverse("institution:team")

    def test_owner_sees_role_and_management_controls(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.url)

        self.assertContains(response, "Administrador da organização")
        self.assertContains(response, "Convidar membro")
        self.assertContains(response, 'class="team-member__manage"', count=1)
        self.assertContains(response, 'name="action" value="change-role"')
        self.assertNotContains(response, "Somente o administrador")

    def test_invite_validation_feedback_uses_the_shared_row(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.url,
            {
                "action": "add",
                "organization": str(self.organization.id),
                "identifier": "e-mail-inválido",
                "role": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "team-add-form__feedback")
        self.assertContains(response, 'data-field-error-for="id_identifier"')
        self.assertContains(response, 'data-field-error-for="id_role"')
        self.assertContains(response, 'id="id_role_helptext"')
        self.assertContains(
            response, 'aria-describedby="id_role_helptext id_role_error"'
        )
        self.assertContains(response, "Escolha o acesso certo para cada pessoa")

    def test_institution_role_help_is_available_before_inviting_or_changing_role(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.url)

        self.assertContains(response, "Permissões nesta instituição:")
        self.assertContains(response, "Cria, edita e encerra cotações da instituição.")
        self.assertContains(
            response, "Escolhe a proposta vencedora, cria votações internas"
        )
        self.assertContains(response, "quando incluído como participante")
        self.assertContains(response, 'aria-describedby="team-role-scope"')
        self.assertContains(response, 'href="#team-role-guide-title"', count=1)
        self.assertNotContains(response, "Permissões neste fornecedor:")

    def test_supplier_role_help_does_not_grant_institution_decisions(self):
        self.organization.kind = Organization.Kind.SUPPLIER
        self.organization.save(update_fields=["kind"])
        self.client.force_login(self.owner)

        response = self.client.get(reverse("supplier:team"))

        self.assertContains(response, "Permissões neste fornecedor:")
        self.assertContains(response, "Envia e atualiza propostas do fornecedor")
        self.assertContains(response, "Não envia ou atualiza propostas;")
        self.assertContains(response, "Não decide pela instituição.")
        self.assertNotContains(response, "Permissões nesta instituição:")

    def test_member_can_read_role_help_without_receiving_management_controls(self):
        self.client.force_login(self.member)

        response = self.client.get(self.url)

        self.assertContains(response, "Escolha o acesso certo para cada pessoa")
        self.assertContains(response, "Reúne as permissões de Solicitante e Aprovador")
        self.assertNotContains(response, "Enviar convite")
        self.assertNotContains(response, 'name="role"')

    def test_selected_organization_persists_across_workspace_pages(self):
        alternate_membership = OrganizationMembership.objects.create(
            organization=self.other_organization,
            user=self.owner,
            role=OrganizationMembership.Role.MEMBER,
        )
        self.client.force_login(self.owner)

        response = self.client.get(
            self.url,
            {"organization": str(self.other_organization.id)},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["active_membership"], alternate_membership)

        response = self.client.get(reverse("institution:dashboard"))
        self.assertEqual(response.context["workspace_membership"], alternate_membership)

    def test_workspace_switcher_changes_the_active_organization(self):
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Principal",
            cnpj="12345678000192",
            email="fornecedor@example.com",
            address="Rua do Fornecedor, 1",
        )
        OrganizationMembership.objects.create(
            organization=supplier,
            user=self.owner,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("institution:organization-switch"),
            {"organization": str(supplier.id)},
        )

        self.assertRedirects(response, reverse("supplier:dashboard"))
        response = self.client.get(reverse("supplier:dashboard"))
        self.assertEqual(
            response.context["workspace_membership"].organization, supplier
        )

    def test_platform_admin_only_uses_admin_area(self):
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Administrativo",
            cnpj="12345678000193",
            email="fornecedor-administrativo@example.com",
            address="Rua do Fornecedor, 2",
        )
        OrganizationMembership.objects.create(
            organization=supplier,
            user=self.owner,
            role=OrganizationMembership.Role.OWNER,
        )
        self.owner.is_staff = True
        self.owner.is_superuser = True
        self.owner.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("institution:organization-switch"),
            {"organization": str(supplier.id)},
            follow=True,
        )

        self.assertRedirects(response, reverse("core:admin-support"))
        self.assertEqual(
            response.context["workspace_privilege"],
            "Administrador do sistema",
        )
        self.assertNotContains(response, "workspace-organization-switcher")
        for route_name in (
            "institution:dashboard",
            "institution:quote-create",
            "institution:support",
            "supplier:proposal-list",
        ):
            self.assertRedirects(
                self.client.get(reverse(route_name)),
                reverse("core:admin-support"),
            )

    def test_member_cannot_manage_team(self):
        self.client.force_login(self.member)

        response = self.client.post(
            self.url,
            {
                "action": "add",
                "organization": str(self.organization.id),
                "identifier": self.new_member.email,
                "role": OrganizationMembership.Role.APPROVER,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(
            OrganizationMembership.objects.filter(
                organization=self.organization, user=self.new_member
            ).exists()
        )

    def test_member_list_is_a_safe_dto_without_email_addresses(self):
        self.client.force_login(self.member)

        response = self.client.get(self.url)

        team_member = next(
            item
            for item in response.context["team_members"]
            if item.id == self.member_membership.id
        )
        self.assertIsNone(team_member.email)
        self.assertFalse(hasattr(team_member, "user"))
        self.assertEqual(team_member.display_name, self.member.full_name)
        self.assertNotContains(response, self.owner.email)

    def test_manager_list_is_a_safe_dto_with_authorized_email_addresses(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.url)

        team_member = next(
            item
            for item in response.context["team_members"]
            if item.id == self.owner_membership.id
        )
        self.assertEqual(team_member.email, self.owner.email)
        self.assertFalse(hasattr(team_member, "user"))

    def test_non_owner_profile_fields_are_read_only(self):
        self.client.force_login(self.member)

        response = self.client.get(reverse("institution:profile"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            all(
                field.disabled
                for field in response.context["profile_form"].fields.values()
            )
        )
        self.assertContains(response, 'aria-describedby="id_email_helptext"')
        self.assertContains(response, 'id="id_email_helptext"', count=1)
        self.assertContains(response, 'aria-describedby="profile-cnpj-helptext"')

    def test_email_change_requires_confirmation_before_it_is_applied(self):
        self.organization.is_verified = True
        self.organization.save(update_fields=["is_verified", "updated_at"])
        self.client.force_login(self.owner)
        profile_url = reverse("institution:profile")

        response = self.client.post(
            profile_url,
            {
                "legal_name": self.organization.legal_name,
                "trade_name": self.organization.trade_name,
                "email": "novo-contato@example.com",
                "phone": self.organization.phone,
                "address": "Novo endereço, 2",
            },
        )

        self.assertRedirects(response, profile_url)
        self.organization.refresh_from_db()
        self.assertEqual(self.organization.email, "principal@example.com")
        self.assertTrue(self.organization.is_verified)
        self.assertEqual(self.organization.address, "Novo endereço, 2")
        verification = OrganizationEmailVerificationToken.objects.get(
            organization=self.organization
        )
        self.assertEqual(verification.email, "novo-contato@example.com")
        self.assertIsNone(verification.used_at)
        self.assertEqual(mail.outbox[0].to, ["novo-contato@example.com"])
        confirmation_path = re.search(
            r"http://testserver(/conta/confirmar-email-organizacao/[^\s]+/)",
            mail.outbox[0].body,
        ).group(1)

        self.assertEqual(self.client.get(confirmation_path).status_code, 200)
        confirmation_response = self.client.post(confirmation_path)

        self.assertRedirects(
            confirmation_response,
            reverse("institution:dashboard"),
        )
        self.organization.refresh_from_db()
        verification.refresh_from_db()
        self.assertEqual(self.organization.email, "novo-contato@example.com")
        self.assertTrue(self.organization.is_verified)
        self.assertIsNotNone(verification.used_at)
        self.assertTrue(
            AuditEvent.objects.filter(
                action="organization.email_verified",
                target_id=str(self.organization.pk),
            ).exists()
        )
        self.assertEqual(self.client.post(confirmation_path).status_code, 400)

    def test_owner_can_invite_existing_account_and_member_accepts(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.url,
            {
                "action": "add",
                "organization": str(self.organization.id),
                "identifier": self.new_member.email,
                "role": OrganizationMembership.Role.APPROVER,
            },
        )

        expected_url = f"{self.url}?organization={self.organization.id}"
        self.assertRedirects(response, expected_url)
        invitation = TeamInvitation.objects.get(
            organization=self.organization,
            email=self.new_member.email,
        )
        self.assertEqual(invitation.role, OrganizationMembership.Role.APPROVER)
        self.assertFalse(
            OrganizationMembership.objects.filter(
                organization=self.organization,
                user=self.new_member,
            ).exists()
        )
        self.assertEqual(len(mail.outbox), 1)
        invitation_path = re.search(
            r"http://testserver(/conta/convites/[^\s]+/)",
            mail.outbox[0].body,
        ).group(1)

        self.client.force_login(self.new_member)
        accept_response = self.client.post(invitation_path)

        self.assertRedirects(accept_response, reverse("institution:dashboard"))
        membership = OrganizationMembership.objects.get(
            organization=self.organization, user=self.new_member
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.APPROVER)
        self.assertTrue(membership.is_active)
        invitation.refresh_from_db()
        self.assertEqual(invitation.accepted_by, self.new_member)
        self.assertIsNotNone(invitation.accepted_at)

    def test_owner_can_change_or_deactivate_non_owner_member(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.url,
            {
                "action": "change-role",
                "organization": str(self.organization.id),
                "membership": str(self.member_membership.id),
                "role": OrganizationMembership.Role.REQUESTER,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertEqual(
            self.member_membership.role,
            OrganizationMembership.Role.REQUESTER,
        )

        response = self.client.post(
            self.url,
            {
                "action": "deactivate",
                "organization": str(self.organization.id),
                "membership": str(self.member_membership.id),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertFalse(self.member_membership.is_active)

    def test_deactivation_and_removal_revoke_workspace_access(self):
        self.client.force_login(self.owner)

        with patch("bidxchange.services.team.revoke_workspace_access") as revoke:
            self.client.post(
                self.url,
                {
                    "action": "deactivate",
                    "organization": str(self.organization.id),
                    "membership": str(self.member_membership.id),
                },
            )
            self.client.post(
                self.url,
                {
                    "action": "reactivate",
                    "organization": str(self.organization.id),
                    "membership": str(self.member_membership.id),
                },
            )
            self.client.post(
                self.url,
                {
                    "action": "remove",
                    "organization": str(self.organization.id),
                    "membership": str(self.member_membership.id),
                },
            )

        revoke.assert_has_calls(
            [
                call(
                    user_id=self.member.pk,
                    organization_id=self.organization.pk,
                ),
                call(
                    user_id=self.member.pk,
                    organization_id=self.organization.pk,
                ),
            ]
        )
        self.assertEqual(revoke.call_count, 2)

    def test_owner_can_reactivate_or_remove_member_and_member_is_notified(self):
        self.client.force_login(self.owner)

        deactivate_response = self.client.post(
            self.url,
            {
                "action": "deactivate",
                "organization": str(self.organization.id),
                "membership": str(self.member_membership.id),
            },
        )

        self.assertEqual(deactivate_response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.member.refresh_from_db()
        self.assertFalse(self.member_membership.is_active)
        self.assertTrue(self.member.is_active)
        self.assertEqual(mail.outbox[0].to, [self.member.email])
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.member,
                kind="team.membership_deactivated",
            ).exists()
        )
        self.client.force_login(self.member)
        self.assertRedirects(
            self.client.get(reverse("core:workspace-entry")),
            reverse("core:workspace-unavailable"),
        )

        self.client.force_login(self.owner)
        reactivate_response = self.client.post(
            self.url,
            {
                "action": "reactivate",
                "organization": str(self.organization.id),
                "membership": str(self.member_membership.id),
            },
        )

        self.assertEqual(reactivate_response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertTrue(self.member_membership.is_active)
        self.assertEqual(mail.outbox[1].to, [self.member.email])
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.member,
                kind="team.membership_reactivated",
            ).exists()
        )

        membership_id = self.member_membership.pk
        remove_response = self.client.post(
            self.url,
            {
                "action": "remove",
                "organization": str(self.organization.id),
                "membership": str(membership_id),
            },
        )

        self.assertEqual(remove_response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertFalse(self.member_membership.is_active)
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)
        self.assertEqual(mail.outbox[2].to, [self.member.email])
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.member,
                kind="team.membership_removed",
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                action="team.member_removed",
                target_id=str(membership_id),
            ).exists()
        )

    def test_removing_member_preserves_closed_poll_vote(self):
        now = timezone.now()
        category = Category.objects.get(slug="material-escolar")
        quote = Quote.objects.create(
            institution=self.organization,
            category=category,
            created_by=self.owner,
            title="Cotação encerrada",
            description="Itens escolhidos por votação.",
            quantity=10,
            unit="unidade",
            opens_at=now - timedelta(days=2),
            closes_at=now - timedelta(days=1),
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=Quote.Status.CLOSED_WITHOUT_WINNER,
            closed_at=now - timedelta(days=1),
        )
        poll = InternalPoll.objects.create(
            quote=quote,
            created_by=self.owner,
            title="Escolha final",
            description="Votação encerrada.",
            closes_at=now - timedelta(hours=1),
            status=InternalPoll.Status.CLOSED,
            closed_at=now - timedelta(hours=1),
        )
        option = PollOption.objects.create(poll=poll, label="Fornecedor escolhido")
        participant = PollParticipant.objects.create(
            poll=poll,
            membership=self.member_membership,
        )
        vote = PollVote.objects.create(participant=participant, option=option)

        with self.assertRaises(ProtectedError):
            self.member_membership.delete()

        votes_before = PollVote.objects.filter(option=option).count()
        self.client.force_login(self.owner)
        response = self.client.post(
            self.url,
            {
                "action": "remove",
                "organization": str(self.organization.id),
                "membership": str(self.member_membership.id),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertFalse(self.member_membership.is_active)
        self.assertEqual(PollVote.objects.filter(option=option).count(), votes_before)
        self.assertTrue(PollParticipant.objects.filter(pk=participant.pk).exists())
        self.assertTrue(PollVote.objects.filter(pk=vote.pk).exists())

    def test_invitation_creates_verified_account_for_new_member(self):
        self.client.force_login(self.owner)
        invited_email = "pessoa-convidada@example.com"

        response = self.client.post(
            self.url,
            {
                "action": "add",
                "organization": str(self.organization.id),
                "identifier": invited_email,
                "role": OrganizationMembership.Role.REQUESTER,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(get_user_model().objects.filter(email=invited_email).exists())
        invitation_path = re.search(
            r"http://testserver(/conta/convites/[^\s]+/)",
            mail.outbox[0].body,
        ).group(1)
        self.client.logout()

        accept_response = self.client.post(
            invitation_path,
            {
                "full_name": "Pessoa Convidada",
                "password1": "Senha-Segura-Convite-2026!",
                "password2": "Senha-Segura-Convite-2026!",
            },
        )

        self.assertRedirects(accept_response, reverse("institution:dashboard"))
        user = get_user_model().objects.get(email=invited_email)
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)
        membership = OrganizationMembership.objects.get(
            organization=self.organization,
            user=user,
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.REQUESTER)
        self.assertEqual(self.client.post(invitation_path).status_code, 400)

    def test_owner_cannot_change_the_owner_or_external_membership(self):
        self.client.force_login(self.owner)

        owner_response = self.client.post(
            self.url,
            {
                "action": "change-role",
                "organization": str(self.organization.id),
                "membership": str(self.owner_membership.id),
                "role": OrganizationMembership.Role.MEMBER,
            },
        )
        external_response = self.client.post(
            self.url,
            {
                "action": "deactivate",
                "organization": str(self.organization.id),
                "membership": str(self.other_membership.id),
            },
        )
        owner_reactivate_response = self.client.post(
            self.url,
            {
                "action": "reactivate",
                "organization": str(self.organization.id),
                "membership": str(self.owner_membership.id),
            },
        )
        owner_remove_response = self.client.post(
            self.url,
            {
                "action": "remove",
                "organization": str(self.organization.id),
                "membership": str(self.owner_membership.id),
            },
        )

        self.assertEqual(owner_response.status_code, 403)
        self.assertEqual(external_response.status_code, 404)
        self.assertEqual(owner_reactivate_response.status_code, 403)
        self.assertEqual(owner_remove_response.status_code, 403)
        self.owner_membership.refresh_from_db()
        self.other_membership.refresh_from_db()
        self.assertEqual(self.owner_membership.role, OrganizationMembership.Role.OWNER)
        self.assertTrue(self.other_membership.is_active)
