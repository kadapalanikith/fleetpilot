from enum import StrEnum


class AccountStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    PENDING = "pending"


class OrganizationStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"


class OrganizationRole(StrEnum):
    ORG_ADMIN = "org_admin"
    FLEET_MANAGER = "fleet_manager"
    DRIVER = "driver"


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"


class DeviceStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class DeviceSyncStatus(StrEnum):
    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"


class VehicleStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    ARCHIVED = "archived"


class VehicleType(StrEnum):
    TRUCK = "truck"
    VAN = "van"
    CAR = "car"
    BUS = "bus"
    MOTORCYCLE = "motorcycle"
    OTHER = "other"


class FuelType(StrEnum):
    DIESEL = "diesel"
    PETROL = "petrol"
    ELECTRIC = "electric"
    HYBRID = "hybrid"
    CNG = "cng"
    OTHER = "other"


class DriverEmploymentStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"
