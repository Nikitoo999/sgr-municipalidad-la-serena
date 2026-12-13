from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("operaciones", "0024_merge_metas_periodos"),
    ]

    operations = [
        migrations.AddField(
            model_name="tubeentry",
            name="source_attention",
            field=models.OneToOneField(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="tube_entry",
                to="operaciones.attention",
                verbose_name="Atención de origen",
            ),
        ),
    ]
