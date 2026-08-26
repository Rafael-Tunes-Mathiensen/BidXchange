from django.db import migrations


DEFAULT_CATEGORIES = (
    ("Tecnologia", "tecnologia"),
    ("Material escolar", "material-escolar"),
    ("Papelaria e escritorio", "papelaria-escritorio"),
    ("Mobiliario", "mobiliario"),
    ("Laboratorio", "laboratorio"),
    ("Uniformes", "uniformes"),
    ("Alimentacao", "alimentacao"),
    ("Servicos", "servicos"),
)


def create_categories(apps, schema_editor):
    category_model = apps.get_model("bidxchange", "Category")
    for name, slug in DEFAULT_CATEGORIES:
        category_model.objects.get_or_create(slug=slug, defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [("bidxchange", "0001_initial")]

    operations = [migrations.RunPython(create_categories, migrations.RunPython.noop)]
