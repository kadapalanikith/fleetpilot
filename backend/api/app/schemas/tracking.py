import math
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

FreshnessStatus = Literal["live", "delayed", "stale", "offline"]
MovementStatus = Literal["moving", "stopped", "unknown"]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


class PositionPointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    gps_device_id: uuid.UUID
    vehicle_id: uuid.UUID | None
    latitude: float
    longitude: float
    altitude_m: float
    speed_kmh: float
    course_deg: float
    valid: bool
    gps_time: datetime
    server_time: datetime


class LiveVehicleStatusResponse(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_name: str
    registration_number: str
    vehicle_type: str
    driver_name: str | None = None
    gps_device_id: uuid.UUID | None = None
    latitude: float | None = None
    longitude: float | None = None
    speed_kmh: float | None = None
    course_deg: float | None = None
    gps_time: datetime | None = None
    freshness: FreshnessStatus
    movement_status: MovementStatus


class VehicleHistoryResponse(BaseModel):
    vehicle_id: uuid.UUID
    point_count: int
    estimated_distance_km: float
    points: list[PositionPointResponse]
