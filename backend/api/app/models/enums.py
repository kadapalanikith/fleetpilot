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


class TripStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class GeofenceGeometryType(StrEnum):
    CIRCLE = "circle"
    POLYGON = "polygon"


class GeofenceStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class GeofencePresenceState(StrEnum):
    UNKNOWN = "unknown"
    INSIDE = "inside"
    OUTSIDE = "outside"


class AlertType(StrEnum):
    GEOFENCE_ENTRY = "geofence_entry"
    GEOFENCE_EXIT = "geofence_exit"
    UNEXPECTED_STOP = "unexpected_stop"
    EXCESSIVE_IDLE = "excessive_idle"
    SPEED_THRESHOLD = "speed_threshold"
    COMMUNICATION_LOST = "communication_lost"


class AlertSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
