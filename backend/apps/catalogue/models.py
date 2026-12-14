from django.db import models

from apps.core.geo import haversine_km
from apps.core.models import UUIDModel


class ServiceCategory(models.TextChoices):
    NURSING = "nursing", "Home nursing"
    MATERNAL = "maternal", "Maternal and newborn"
    ELDERLY = "elderly", "Elderly support"
    WOUND = "wound", "Wound care"
    CHRONIC = "chronic", "Chronic condition support"
    WELLNESS = "wellness", "Health checks"


class ServiceArea(UUIDModel):
    """A Nairobi neighbourhood the business can reach. Managed by administrators."""

    name = models.CharField(max_length=80, unique=True)
    sub_county = models.CharField(max_length=80, blank=True)
    delivery_fee_kes = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Optional centre of the covered area, in decimal degrees.",
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Optional centre of the covered area, in decimal degrees.",
    )
    radius_km = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text="Coverage radius around the centre. Zero means address-only checks.",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "service area"
        verbose_name_plural = "service areas"

    def __str__(self) -> str:
        return self.name

    @property
    def has_coverage_zone(self) -> bool:
        return self.latitude is not None and self.longitude is not None and self.radius_km > 0

    def covers(self, latitude, longitude) -> bool:
        """True when a pin is inside the radius. An area without a zone accepts any pin."""
        if not self.has_coverage_zone:
            return True
        if latitude is None or longitude is None:
            return False
        distance = haversine_km(self.latitude, self.longitude, latitude, longitude)
        return distance <= float(self.radius_km)


class Service(UUIDModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    category = models.CharField(max_length=24, choices=ServiceCategory.choices)
    summary = models.CharField(max_length=220)
    description = models.TextField()
    duration_minutes = models.PositiveSmallIntegerField(default=60)
    price_kes = models.DecimalField(max_digits=10, decimal_places=2)
    preparation = models.TextField(blank=True, help_text="What the patient should prepare.")
    clinical_scope = models.TextField(
        blank=True, help_text="Scope notes visible to administrators and nurses."
    )
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "service"
        verbose_name_plural = "services"

    def __str__(self) -> str:
        return self.name
