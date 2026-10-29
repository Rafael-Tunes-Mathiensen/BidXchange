from django.db import migrations

SUPPLIER_CATEGORIES = (
    ("Materiais esportivos", "materiais-esportivos"),
    ("Livros e material didático", "livros-material-didatico"),
    ("Limpeza e higiene", "limpeza-higiene"),
    ("Manutenção e reformas", "manutencao-reformas"),
    ("Transporte", "transporte"),
)


def create_categories(apps, schema_editor):
    category_model = apps.get_model("bidxchange", "Category")
    for name, slug in SUPPLIER_CATEGORIES:
        # Nome e slug são únicos: não recrie categorias já existentes sob
        # outro slug ou com outra capitalização.
        if (
            category_model.objects.filter(slug=slug).exists()
            or category_model.objects.filter(name__iexact=name).exists()
        ):
            continue
        category_model.objects.create(name=name, slug=slug)


class Migration(migrations.Migration):
    dependencies = [("bidxchange", "0007_quote_decision_preferences")]

    operations = [migrations.RunPython(create_categories, migrations.RunPython.noop)]
