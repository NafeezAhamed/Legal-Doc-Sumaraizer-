import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='textentry',
            name='quality_flag',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='textentry',
            name='flag_reason',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='textentry',
            name='is_bookmarked',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='textentry',
            name='target_language',
            field=models.CharField(default='Bengali', max_length=20),
        ),
        migrations.AddField(
            model_name='textentry',
            name='share_token',
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
        migrations.AddField(
            model_name='textentry',
            name='is_public',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='textentry',
            name='trust_score',
            field=models.IntegerField(default=0),
        ),
        migrations.AddField(
            model_name='textentry',
            name='trust_label',
            field=models.CharField(default='', max_length=10),
        ),
    ]
