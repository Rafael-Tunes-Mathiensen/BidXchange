from django.db import migrations


CATEGORY_NAMES = {
    "papelaria-escritorio": "Papelaria e escritório",
    "mobiliario": "Mobiliário",
    "laboratorio": "Laboratório",
    "alimentacao": "Alimentação",
    "servicos": "Serviços",
}


def update_category_names(apps, schema_editor):
    category_model = apps.get_model("bidxchange", "Category")
    for slug, name in CATEGORY_NAMES.items():
        category_model.objects.filter(slug=slug).update(name=name)


class Migration(migrations.Migration):
    dependencies = [("bidxchange", "0003_alter_proposal_status")]

    operations = [
        migrations.RunPython(update_category_names, migrations.RunPython.noop),
    ]
