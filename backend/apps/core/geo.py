"""Geographic helpers. Nairobi service areas use a simple radius rule."""
from math import asin, cos, radians, sin, sqrt
from urllib.parse import quote

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometres between two points."""
    lat1, lng1, lat2, lng2 = map(float, (lat1, lng1, lat2, lng2))
    d_lat = radians(lat2 - lat1)
    d_lng = radians(lng2 - lng1)
    a = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def maps_url(*, latitude=None, longitude=None, address: str = "") -> str:
    """A Google Maps directions link. Coordinates win when a pin was captured."""
    if latitude is not None and longitude is not None:
        destination = f"{latitude},{longitude}"
    elif address:
        destination = quote(address, safe="")
    else:
        return ""
    return f"https://www.google.com/maps/dir/?api=1&destination={destination}"
