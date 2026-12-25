from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TraccarServerInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int | None = None
    version: str | None = None
    registration: bool | None = None


class TraccarDevice(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    name: str
    unique_id: str = Field(alias="uniqueId")
    status: str | None = None
    disabled: bool = False
    last_update: datetime | None = Field(default=None, alias="lastUpdate")
    position_id: int | None = Field(default=None, alias="positionId")


class TraccarPosition(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int | None = None
    device_id: int = Field(alias="deviceId")
    protocol: str | None = None
    device_time: datetime | None = Field(default=None, alias="deviceTime")
    fix_time: datetime = Field(alias="fixTime")
    server_time: datetime | None = Field(default=None, alias="serverTime")
    valid: bool = True
    latitude: float
    longitude: float
    altitude: float = 0.0
    speed: float = 0.0  # Traccar reports speed in knots
    course: float = 0.0
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("latitude")
    @classmethod
    def validate_lat(cls, value: float) -> float:
        if not (-90.0 <= value <= 90.0):
            raise ValueError("Latitude must be between -90 and 90")
        return value

    @field_validator("longitude")
    @classmethod
    def validate_lon(cls, value: float) -> float:
        if not (-180.0 <= value <= 180.0):
            raise ValueError("Longitude must be between -180 and 180")
        return value


class TraccarEvent(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int | None = None
    type: str
    event_time: datetime = Field(alias="eventTime")
    device_id: int = Field(alias="deviceId")
    position_id: int | None = Field(default=None, alias="positionId")
    attributes: dict[str, Any] = Field(default_factory=dict)


class TraccarSocketMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    devices: list[TraccarDevice] = Field(default_factory=list)
    positions: list[TraccarPosition] = Field(default_factory=list)
    events: list[TraccarEvent] = Field(default_factory=list)
