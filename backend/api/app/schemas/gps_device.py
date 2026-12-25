import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import DeviceStatus, DeviceSyncStatus


class GpsDeviceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    unique_id: str = Field(min_length=3, max_length=128)
    protocol: str | None = Field(default=None, max_length=64)

    @field_validator("name", "unique_id")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be blank")
        return cleaned


class GpsDeviceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    protocol: str | None = Field(default=None, max_length=64)
    status: DeviceStatus | None = None


class GpsDeviceAssignVehicleRequest(BaseModel):
    vehicle_id: uuid.UUID | None = None


class GpsDeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    unique_id: str
    traccar_device_id: int | None
    protocol: str | None
    status: DeviceStatus
    sync_status: DeviceSyncStatus
    last_sync_error: str | None
    last_synced_at: datetime | None
    last_communication_at: datetime | None
    vehicle_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
