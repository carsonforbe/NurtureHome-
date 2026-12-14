"""Seed the approved email and SMS templates once. Later edits are made in the dashboard."""
from django.db import migrations


def seed(apps, schema_editor):
    from apps.messaging.templates import TEMPLATES

    MessageTemplate = apps.get_model("messaging", "MessageTemplate")
    for item in TEMPLATES:
        MessageTemplate.objects.get_or_create(
            key=item["key"],
            channel=item["channel"],
            defaults={
                "subject": item["subject"],
                "body": item["body"],
                "is_active": True,
            },
        )


def unseed(apps, schema_editor):
    MessageTemplate = apps.get_model("messaging", "MessageTemplate")
    MessageTemplate.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("messaging", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
