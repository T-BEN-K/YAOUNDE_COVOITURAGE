from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("reservations", "0006_remove_reservation_categorie_acceptee"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="reservation",
            name="fin_passager",
        ),
    ]
