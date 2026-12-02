from django.db import migrations

# Catálogo padrão consolidado de 0002, 0004 e 0008, com os nomes atuais.
DEFAULT_CATEGORIES = (
    ("Tecnologia", "tecnologia"),
    ("Material escolar", "material-escolar"),
    ("Papelaria e escritório", "papelaria-escritorio"),
    ("Mobiliário", "mobiliario"),
    ("Laboratório", "laboratorio"),
    ("Uniformes", "uniformes"),
    ("Alimentação", "alimentacao"),
    ("Serviços", "servicos"),
    ("Materiais esportivos", "materiais-esportivos"),
    ("Livros e material didático", "livros-material-didatico"),
    ("Limpeza e higiene", "limpeza-higiene"),
    ("Manutenção e reformas", "manutencao-reformas"),
    ("Transporte", "transporte"),
)


def restore_default_categories(apps, schema_editor):
    """Recria as categorias padrão ausentes sem alterar as existentes."""

    category_model = apps.get_model("bidxchange", "Category")
    categories = category_model.objects.using(schema_editor.connection.alias)
    for name, slug in DEFAULT_CATEGORIES:
        if (
            categories.filter(slug=slug).exists()
            or categories.filter(name__iexact=name).exists()
        ):
            continue
        categories.create(name=name, slug=slug)


class Migration(migrations.Migration):
    dependencies = [("bidxchange", "0011_support_request_attachment")]

    operations = [
        migrations.RunPython(restore_default_categories, migrations.RunPython.noop),
    ]
