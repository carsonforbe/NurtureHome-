from django.core.management.base import BaseCommand

from apps.messaging.services import deliver_due


class Command(BaseCommand):
    help = "Deliver queued email and SMS messages whose retry time has arrived."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        count = deliver_due(limit=options["limit"])
        self.stdout.write(self.style.SUCCESS(f"Delivery sweep finished: {count} attempted."))
