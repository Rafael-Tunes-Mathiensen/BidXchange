from django.db import migrations
from django.db.models import F


def mark_verified_organization_emails(apps, schema_editor):
    """Preserve a verificacao de organizacoes cujo responsavel ja confirmou o e-mail."""

    Organization = apps.get_model("accounts", "Organization")
    Organization.objects.filter(
        is_verified=False,
        memberships__role="OWNER",
        memberships__is_active=True,
        memberships__user__email_verified_at__isnull=False,
        email__iexact=F("memberships__user__email"),
    ).update(is_verified=True)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_organizationemailverificationtoken"),
    ]

    operations = [
        migrations.RunPython(
            mark_verified_organization_emails,
            migrations.RunPython.noop,
        ),
    ]
