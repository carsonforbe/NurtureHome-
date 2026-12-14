from django.core.management.base import BaseCommand

from apps.messaging.services import visit_reminders


class Command(BaseCommand):
    help = "Queue visit reminders for visits inside the reminder window."

    def handle(self, *args, **options):
        result = visit_reminders()
        self.stdout.write(
            self.style.SUCCESS(
                f"Reminders queued for {result['queued']} visits; {result['skipped']} skipped."
            )
        )
