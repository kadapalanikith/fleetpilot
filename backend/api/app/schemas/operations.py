import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    GeofenceGeometryType,
    GeofenceStatus,
    TripStatus,
)
from app.schemas.tracking import PositionPointResponse


class TripDetectRequest(BaseModel):
    vehicle_id: uuid.UUID
    from_time: datetime
    to_time: datetime


class TripResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    vehicle_id: uuid.UUID
    gps_device_id: uuid.UUID | None
    status: TripStatus
    start_time: datetime
    end_time: datetime
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    distance_km: float
    duration_seconds: int
    max_speed_kmh: float
    avg_speed_kmh: float
    point_count: int


class TripDetailResponse(BaseModel):
    trip: TripResponse
    route_points: list[PositionPointResponse]


class GeofenceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    geometry_type: GeofenceGeometryType
    center_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    center_lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    radius_m: float | None = Field(default=None, gt=10.0, le=100_000.0)
    polygon_coordinates: list[list[float]] | None = None

    @model_validator(mode="after")
    def validate_geometry(self) -> "GeofenceCreateRequest":
        if self.geometry_type == GeofenceGeometryType.CIRCLE:
            if self.center_lat is None or self.center_lon is None or self.radius_m is None:
                raise ValueError("Circle geofences require center_lat, center_lon, and radius_m")
        elif self.geometry_type == GeofenceGeometryType.POLYGON:
            if not self.polygon_coordinates or len(self.polygon_coordinates) < 3:
                raise ValueError("Polygon geofences require at least 3 [lat, lon] points")
            for pt in self.polygon_coordinates:
                if len(pt) != 2 or not (-90.0 <= pt[0] <= 90.0) or not (-180.0 <= pt[1] <= 180.0):
                    raise ValueError("Each polygon vertex must be a valid [lat, lon] pair")
        return self


class GeofenceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    center_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    center_lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    radius_m: float | None = Field(default=None, gt=10.0, le=100_000.0)
    polygon_coordinates: list[list[float]] | None = None
    status: GeofenceStatus | None = None


class GeofenceAssignVehiclesRequest(BaseModel):
    vehicle_ids: list[uuid.UUID]


class GeofenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    geometry_type: GeofenceGeometryType
    center_lat: float | None
    center_lon: float | None
    radius_m: float | None
    polygon_json: list[list[float]] | None
    status: GeofenceStatus
    vehicle_ids: list[uuid.UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    vehicle_id: uuid.UUID | None
    gps_device_id: uuid.UUID | None
    geofence_id: uuid.UUID | None
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    description: str
    event_time: datetime
    status: AlertStatus
    acknowledged_by_user_id: uuid.UUID | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    metadata_json: dict[str, Any]
    created_at: datetime
