from decimal import Decimal

import pytest

from apps.catalogue.models import Service, ServiceArea, ServiceCategory

pytestmark = pytest.mark.django_db


def create_service(**kwargs):
    defaults = {
        "name": "Home nursing visit",
        "slug": "home-nursing-visit",
        "category": ServiceCategory.NURSING,
        "summary": "Nursing care at home.",
        "description": "A nurse visits.",
        "duration_minutes": 60,
        "price_kes": Decimal("4500.00"),
    }
    defaults.update(kwargs)
    return Service.objects.create(**defaults)


class TestCatalogue:
    def test_services_are_public_and_exclude_inactive(self, api):
        create_service()
        create_service(name="Retired service", slug="retired", is_active=False)
        response = api.get("/api/v1/catalogue/services")
        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["price_kes"] == "4500.00"

    def test_service_detail_uses_slug_and_hides_prices_of_inactive(self, api):
        service = create_service()
        response = api.get(f"/api/v1/catalogue/services/{service.slug}")
        assert response.status_code == 200
        assert response.data["category_label"] == "Home nursing"
        create_service(name="Gone", slug="gone", is_active=False)
        assert api.get("/api/v1/catalogue/services/gone").status_code == 404

    def test_service_areas_are_public_and_exclude_inactive(self, api):
        ServiceArea.objects.create(name="Westlands", sub_county="Westlands", delivery_fee_kes=200)
        ServiceArea.objects.create(name="Closed area", is_active=False)
        response = api.get("/api/v1/catalogue/service-areas")
        assert response.status_code == 200
        assert [area["name"] for area in response.data] == ["Westlands"]
        assert response.data[0]["delivery_fee_kes"] == "200.00"
