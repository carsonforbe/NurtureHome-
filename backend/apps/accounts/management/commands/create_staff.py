from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User, UserRole


class Command(BaseCommand):
    help = "Create a nurse or administrator account. MFA enrolment happens at first sign-in."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--phone", default="")
        parser.add_argument("--role", choices=[UserRole.NURSE, UserRole.ADMIN], default=UserRole.NURSE)
        parser.add_argument("--password", default=None, help="Omit to be prompted securely.")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise CommandError("A user with this email already exists.")
        password = options["password"]
        if not password:
            import getpass

            password = getpass.getpass("Password: ")
            confirm = getpass.getpass("Confirm password: ")
            if password != confirm:
                raise CommandError("Passwords do not match.")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc

        user = User.objects.create_user(
            email=email,
            password=password,
            full_name=options["name"],
            phone=options["phone"],
            role=options["role"],
            is_staff=True,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Created {user.role} {user.email}. They must enrol a second factor at first sign-in."
            )
        )
