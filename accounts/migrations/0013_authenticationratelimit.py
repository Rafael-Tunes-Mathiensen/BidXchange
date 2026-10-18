from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0012_organization_structured_address")]

    operations = [
        migrations.CreateModel(
            name="AuthenticationRateLimit",
            fields=[
                (
                    "key",
                    models.CharField(max_length=96, primary_key=True, serialize=False),
                ),
                ("attempts", models.PositiveIntegerField(default=0)),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
        ),
    ]
