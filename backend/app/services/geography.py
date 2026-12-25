"""Geodesic helpers shared by beacon and provider proximity endpoints."""

from __future__ import annotations

from math import asin, cos, radians, sin, sqrt


EARTH_MEAN_RADIUS_KM = 6371.0088


def haversine_km(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    """Return great-circle distance in kilometers using the mean Earth radius."""
    phi_a = radians(latitude_a)
    phi_b = radians(latitude_b)
    delta_phi = radians(latitude_b - latitude_a)
    delta_lambda = radians(longitude_b - longitude_a)
    haversine = (
        sin(delta_phi / 2) ** 2
        + cos(phi_a) * cos(phi_b) * sin(delta_lambda / 2) ** 2
    )
    central_angle = 2 * asin(min(1.0, sqrt(haversine)))
    return EARTH_MEAN_RADIUS_KM * central_angle
