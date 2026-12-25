from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.integrations.traccar.schemas import TraccarPosition

KNOTS_TO_KMH = 1.852


@dataclass(frozen=True)
class NormalizedPosition:
    traccar_position_id: int | None
    traccar_device_id: int
    protocol: str | None
    latitude: float
    longitude: float
    altitude_m: float
    speed_kmh: float
    course_deg: float
    valid: bool
    gps_time: datetime
    server_time: datetime
    attributes: dict[str, Any]


def normalize_traccar_position(position: TraccarPosition) -> NormalizedPosition:
    gps_time = position.fix_time
    if gps_time.tzinfo is None:
        gps_time = gps_time.replace(tzinfo=UTC)

    server_time = position.server_time or datetime.now(UTC)
    if server_time.tzinfo is None:
        server_time = server_time.replace(tzinfo=UTC)

    speed_kmh = round(max(0.0, float(position.speed)) * KNOTS_TO_KMH, 2)
    course_deg = float(position.course) % 360.0

    return NormalizedPosition(
        traccar_position_id=position.id,
        traccar_device_id=position.device_id,
        protocol=position.protocol,
        latitude=position.latitude,
        longitude=position.longitude,
        altitude_m=float(position.altitude),
        speed_kmh=speed_kmh,
        course_deg=course_deg,
        valid=bool(position.valid),
        gps_time=gps_time,
        server_time=server_time,
        attributes=position.attributes or {},
    )
