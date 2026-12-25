import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import (
    DeviceStatus,
    DeviceSyncStatus,
    DriverEmploymentStatus,
    FuelType,
    VehicleStatus,
    VehicleType,
)


class DriverCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    licence_number: str | None = Field(default=None, max_length=64)
    licence_expiry_date: date | None = None

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Driver name must be at least 2 characters")
        return cleaned


class DriverUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    licence_number: str | None = Field(default=None, max_length=64)
    licence_expiry_date: date | None = None
    employment_status: DriverEmploymentStatus | None = None


class DriverAssignVehicleRequest(BaseModel):
    vehicle_id: uuid.UUID | None = None


class DriverSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    phone_number: str | None
    employment_status: DriverEmploymentStatus


class DriverResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    full_name: str
    phone_number: str | None
    email: str | None
    licence_number: str | None
    licence_expiry_date: date | None
    employment_status: DriverEmploymentStatus
    assigned_vehicle_id: uuid.UUID | None = None
    assigned_vehicle_registration: str | None = None
    created_at: datetime
    updated_at: datetime


class VehicleDeviceSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    unique_id: str
    traccar_device_id: int | None
    status: DeviceStatus
    sync_status: DeviceSyncStatus
    last_communication_at: datetime | None


class VehicleCreateRequest(BaseModel):
    registration_number: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=200)
    vehicle_type: VehicleType = VehicleType.TRUCK
    manufacturer: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    manufacturing_year: int | None = Field(default=None, ge=1950, le=2100)
    fuel_type: FuelType = FuelType.DIESEL

    @field_validator("registration_number")
    @classmethod
    def normalize_reg(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return value.strip()


class VehicleUpdateRequest(BaseModel):
    registration_number: str | None = Field(default=None, min_length=2, max_length=64)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    vehicle_type: VehicleType | None = None
    manufacturer: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    manufacturing_year: int | None = Field(default=None, ge=1950, le=2100)
    fuel_type: FuelType | None = None
    status: VehicleStatus | None = None
    assigned_driver_id: uuid.UUID | None = None


class VehicleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    registration_number: str
    name: str
    vehicle_type: VehicleType
    manufacturer: str | None
    model: str | None
    manufacturing_year: int | None
    fuel_type: FuelType
    status: VehicleStatus
    assigned_driver_id: uuid.UUID | None
    assigned_driver: DriverSummaryResponse | None = None
    gps_device: VehicleDeviceSummaryResponse | None = None
    created_at: datetime
    updated_at: datetime


class FleetOverviewResponse(BaseModel):
    total_vehicles: int
    active_vehicles: int
    inactive_vehicles: int
    vehicles_with_recent_gps: int
    vehicles_without_recent_gps: int
    total_drivers: int
    assigned_vehicles: int
    unassigned_vehicles: int
    total_devices: int
    synced_devices: int
