from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Organization, OrganizationMembership


class TeamManagementTests(TestCase):
    def setUp(self):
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
            address="Rua Principal, 1",
        )
        self.other_organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra Escola",
            cnpj="12345678000191",
            email="outra@example.com",
            address="Rua Secundaria, 2",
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
        self.url = reverse("accounts:team")

    def test_owner_sees_role_and_management_controls(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.url)

        self.assertContains(response, "Administrador da organização")
        self.assertContains(response, "Adicionar membro")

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

    def test_owner_can_add_and_assign_non_owner_role(self):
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
        membership = OrganizationMembership.objects.get(
            organization=self.organization, user=self.new_member
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.APPROVER)
        self.assertTrue(membership.is_active)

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

        self.assertEqual(owner_response.status_code, 403)
        self.assertEqual(external_response.status_code, 404)
        self.owner_membership.refresh_from_db()
        self.other_membership.refresh_from_db()
        self.assertEqual(self.owner_membership.role, OrganizationMembership.Role.OWNER)
        self.assertTrue(self.other_membership.is_active)
