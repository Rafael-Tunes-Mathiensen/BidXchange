from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_user_email_verified_at_emailverificationtoken_and_more")]

    operations = [migrations.RemoveField(model_name="user", name="account_type")]
