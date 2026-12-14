"""Create the initial Nairobi areas and services. One command seeds both.

Area centres and a 4 km radius are set only when an area is created, so an administrator's
refinements are never overwritten by a later run.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalogue.models import Service, ServiceArea, ServiceCategory

# name, sub-county, travel fee, approximate latitude, longitude
AREAS = [
    ("Westlands", "Westlands", "200.00", "-1.265900", "36.802800"),
    ("Kilimani", "Dagoretti North", "200.00", "-1.292100", "36.783300"),
    ("Lavington", "Dagoretti North", "250.00", "-1.276700", "36.769400"),
    ("Kileleshwa", "Dagoretti North", "200.00", "-1.283300", "36.781900"),
    ("Parklands", "Westlands", "200.00", "-1.262200", "36.817200"),
    ("Karen", "Langata", "400.00", "-1.338700", "36.709000"),
    ("Runda", "Westlands", "400.00", "-1.214700", "36.803600"),
    ("South B", "Starehe", "200.00", "-1.307800", "36.833600"),
    ("South C", "Starehe", "200.00", "-1.303100", "36.823600"),
    ("Gigiri", "Westlands", "350.00", "-1.235300", "36.804200"),
]

SERVICES = [
    {
        "name": "Home nursing visit",
        "slug": "home-nursing-visit",
        "category": ServiceCategory.NURSING,
        "summary": "A scheduled nurse visit for observation, care and family support at home.",
        "description": (
            "A registered nurse visits your home to carry out the nursing care in your plan. "
            "The nurse records observations, completes agreed procedures and explains the next steps."
        ),
        "duration_minutes": 90,
        "price_kes": Decimal("4500.00"),
        "preparation": "Have the patient's medication list and any discharge notes ready.",
        "clinical_scope": "General nursing care within the nurse's scope of practice. No prescribing.",
        "sort_order": 1,
    },
    {
        "name": "Post-surgery recovery visit",
        "slug": "post-surgery-recovery",
        "category": ServiceCategory.NURSING,
        "summary": "Wound review, recovery checks and dressing care after surgery.",
        "description": (
            "A nurse checks the surgical site, changes dressings when required, reviews pain and "
            "mobility, and records progress for your surgeon or clinician."
        ),
        "duration_minutes": 75,
        "price_kes": Decimal("5500.00"),
        "preparation": "Keep discharge instructions, prescribed medicines and dressing supplies nearby.",
        "clinical_scope": "Wound care and post-operative observation. Escalate red flags to emergency care.",
        "sort_order": 2,
    },
    {
        "name": "Maternal and newborn visit",
        "slug": "maternal-newborn",
        "category": ServiceCategory.MATERNAL,
        "summary": "Gentle checks for a new mother and baby in the first weeks at home.",
        "description": (
            "A nurse reviews mother and baby, supports feeding, checks comfort and recovery, and "
            "explains when to seek urgent help."
        ),
        "duration_minutes": 90,
        "price_kes": Decimal("5000.00"),
        "preparation": "Have the mother and baby's clinic cards and any medicines ready.",
        "clinical_scope": "Postnatal observation and feeding support. Urgent newborn signs go to hospital.",
        "sort_order": 3,
    },
    {
        "name": "Elderly care visit",
        "slug": "elderly-care",
        "category": ServiceCategory.ELDERLY,
        "summary": "Attentive nursing support for an older adult at home.",
        "description": (
            "A nurse reviews comfort, skin, mobility, hydration and medication routines, and "
            "supports the family with practical care."
        ),
        "duration_minutes": 120,
        "price_kes": Decimal("4800.00"),
        "preparation": "List all medicines, including supplements, and note recent changes.",
        "clinical_scope": "Supportive nursing care and observation. Does not replace medical review.",
        "sort_order": 4,
    },
    {
        "name": "Wound and dressing care",
        "slug": "wound-dressing-care",
        "category": ServiceCategory.WOUND,
        "summary": "Sterile dressing changes and wound progress checks.",
        "description": (
            "A nurse cleans and dresses a wound using sterile technique, checks healing and "
            "records the appearance for your clinician."
        ),
        "duration_minutes": 60,
        "price_kes": Decimal("3500.00"),
        "preparation": "Have any prescribed dressings or creams ready. Do not remove the current dressing.",
        "clinical_scope": "Wound assessment and dressing care. Signs of infection are escalated.",
        "sort_order": 5,
    },
    {
        "name": "Chronic condition check",
        "slug": "chronic-condition-check",
        "category": ServiceCategory.CHRONIC,
        "summary": "Home observations for blood pressure, glucose and medication routines.",
        "description": (
            "A nurse takes agreed observations, reviews medication routines and records the visit "
            "for your regular clinician. The nurse does not diagnose or change prescriptions."
        ),
        "duration_minutes": 60,
        "price_kes": Decimal("3800.00"),
        "preparation": "Have your monitoring device, medicines and recent clinic notes ready.",
        "clinical_scope": "Observation and adherence support only. No diagnosis or prescribing.",
        "sort_order": 6,
    },
    {
        "name": "Health check at home",
        "slug": "health-check",
        "category": ServiceCategory.WELLNESS,
        "summary": "A routine nursing health review in your own home.",
        "description": (
            "A nurse records basic observations, discusses your health priorities and writes a "
            "summary you can share with your clinician."
        ),
        "duration_minutes": 45,
        "price_kes": Decimal("3000.00"),
        "preparation": "Have your clinic card and any home readings ready.",
        "clinical_scope": "Routine observation and health education. Not a diagnostic consultation.",
        "sort_order": 7,
    },
]


class Command(BaseCommand):
    help = "Create or update the initial Nairobi service areas and nursing services."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-prices",
            action="store_true",
            help="Update prices and descriptions on existing services from this file.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        for name, sub_county, fee, latitude, longitude in AREAS:
            area, created = ServiceArea.objects.get_or_create(
                name=name,
                defaults={
                    "sub_county": sub_county,
                    "delivery_fee_kes": Decimal(fee),
                    "latitude": Decimal(latitude),
                    "longitude": Decimal(longitude),
                    "radius_km": Decimal("4.00"),
                    "is_active": True,
                },
            )
            if not created:
                ServiceArea.objects.filter(pk=area.pk).update(
                    sub_county=sub_county,
                    delivery_fee_kes=Decimal(fee),
                    is_active=True,
                )

        for item in SERVICES:
            defaults = dict(item)
            defaults.pop("slug")
            exists = Service.objects.filter(slug=item["slug"]).exists()
            if exists and not options["reset_prices"]:
                defaults.pop("price_kes", None)
                defaults.pop("description", None)
            Service.objects.update_or_create(slug=item["slug"], defaults=defaults)

        self.stdout.write(
            self.style.SUCCESS(
                f"Catalogue ready: {ServiceArea.objects.count()} areas, "
                f"{Service.objects.count()} services."
            )
        )
