from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("trajets", "0003_alter_tarif_unique_together_remove_tarif_categorie_and_more"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="ligne",
            name="description",
        ),
        migrations.RemoveField(
            model_name="variante",
            name="duree_estimee_minutes",
        ),
    ]
