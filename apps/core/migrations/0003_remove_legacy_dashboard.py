from django.db import migrations


def remove_legacy_dashboard(apps, schema_editor):
    schema_editor.execute('DROP TABLE IF EXISTS "dashboard_generatedreport"')
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.filter(app_label="dashboard").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("core", "0002_notification_target_url"),
    ]

    operations = [
        migrations.RunPython(remove_legacy_dashboard, migrations.RunPython.noop),
    ]
