"""Beacons endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Beacon
from ..schemas import BeaconOut
from ..services.geography import haversine_km

router = APIRouter(prefix="/api/beacons", tags=["beacons"])

MAX_LIMIT = 100


def _page(query, limit: int, offset: int):
    total = query.count()
    rows = query.limit(limit).offset(offset).all()
    return {"items": rows, "total": total, "limit": limit, "offset": offset}


@router.get("")
def list_beacons(
    q: str | None = Query(default=None),
    county: str | None = Query(default=None),
    category: str | None = Query(default=None),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=25, ge=0.1, le=500),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422,
            detail="latitude and longitude must be supplied together",
        )
    query = db.query(Beacon)
    if q:
        like = f"%{q}%"
        query = query.filter(
            Beacon.name.ilike(like) | Beacon.town.ilike(like) | Beacon.category.ilike(like)
        )
    if county:
        query = query.filter(Beacon.county == county)
    if category:
        query = query.filter(Beacon.category == category)

    if latitude is not None and longitude is not None:
        if db.get_bind().dialect.name == "postgresql":
            spatial_rows = db.execute(
                text(
                    "SELECT beacon_id, "
                    "ST_Distance(location, "
                    "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography) "
                    "/ 1000.0 AS distance_km "
                    "FROM beacon_geographies "
                    "WHERE ST_DWithin(location, "
                    "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography, "
                    ":radius_meters) "
                    "ORDER BY distance_km"
                ),
                {
                    "longitude": longitude,
                    "latitude": latitude,
                    "radius_meters": radius_km * 1000,
                },
            ).all()
            distances = {int(row[0]): float(row[1]) for row in spatial_rows}
            if not distances:
                return {"items": [], "total": 0, "limit": limit, "offset": offset}
            query = query.filter(Beacon.id.in_(list(distances)))
            rows = query.all()
            rows.sort(key=lambda row: distances[row.id])
        else:
            rows = query.all()
            nearby: list[tuple[float, Beacon]] = []
            for row in rows:
                if row.lat is None or row.lng is None:
                    continue
                distance = haversine_km(latitude, longitude, row.lat, row.lng)
                if distance <= radius_km:
                    nearby.append((distance, row))
            nearby.sort(key=lambda item: item[0])
            rows = [row for _, row in nearby]
        total = len(rows)
        page_rows = rows[offset : offset + limit]
        return {
            "items": [BeaconOut.model_validate(row) for row in page_rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    query = query.order_by(Beacon.name)
    page = _page(query, limit, offset)
    page["items"] = [BeaconOut.model_validate(row) for row in page["items"]]
    return page


@router.get("/{beacon_id}", response_model=BeaconOut)
def get_beacon(beacon_id: int, db: Session = Depends(get_db)):
    row = db.get(Beacon, beacon_id)
    if row is None:
        raise HTTPException(status_code=404, detail="beacon not found")
    return row
