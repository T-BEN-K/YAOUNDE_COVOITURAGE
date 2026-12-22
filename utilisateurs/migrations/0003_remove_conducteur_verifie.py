from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("utilisateurs", "0002_alter_conducteur_options_alter_passager_options_and_more"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="conducteur",
            name="verifie",
        ),
    ]
