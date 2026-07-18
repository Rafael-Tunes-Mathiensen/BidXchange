import apps.accounts.models
from django.db import migrations, models


def migrate_user_identity(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for user in User.objects.all().iterator():
        email = (user.email or "").strip().lower()
        if not email:
            email = f"legacy-{user.pk}@invalid.local"

        full_name = f"{user.first_name} {user.last_name}".strip()
        if not full_name:
            full_name = (user.username or "").strip()
        if not full_name:
            full_name = email.split("@", maxsplit=1)[0]

        user.email = email
        user.full_name = full_name[:150]
        user.save(update_fields=["email", "full_name"])


class Migration(migrations.Migration):

    dependencies = [("accounts", "0002_organization_organizationmembership_and_more")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="full_name",
            field=models.CharField(default="", max_length=150, verbose_name="nome completo"),
            preserve_default=False,
        ),
        migrations.RunPython(migrate_user_identity, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="email",
            field=models.EmailField(max_length=254, unique=True, verbose_name="e-mail"),
        ),
        migrations.RemoveField(model_name="user", name="username"),
        migrations.RemoveField(model_name="user", name="first_name"),
        migrations.RemoveField(model_name="user", name="last_name"),
        migrations.AlterModelManagers(
            name="user",
            managers=[("objects", apps.accounts.models.UserManager())],
        ),
    ]
