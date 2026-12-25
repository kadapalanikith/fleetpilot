from enum import StrEnum

from app.models.enums import OrganizationRole


class Permission(StrEnum):
    ORG_READ = "org:read"
    ORG_UPDATE = "org:update"
    MEMBERS_READ = "members:read"
    MEMBERS_MANAGE = "members:manage"
    AUDIT_READ = "audit:read"
    FLEET_READ = "fleet:read"
    FLEET_MANAGE = "fleet:manage"
    DEVICES_READ = "devices:read"
    DEVICES_MANAGE = "devices:manage"
    TRACKING_READ = "tracking:read"
    TRIPS_READ = "trips:read"
    GEOFENCES_READ = "geofences:read"
    GEOFENCES_MANAGE = "geofences:manage"
    ALERTS_READ = "alerts:read"
    ALERTS_MANAGE = "alerts:manage"
    PLATFORM_ADMIN = "platform:admin"


ROLE_PERMISSIONS: dict[OrganizationRole, frozenset[Permission]] = {
    OrganizationRole.ORG_ADMIN: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_UPDATE,
            Permission.MEMBERS_READ,
            Permission.MEMBERS_MANAGE,
            Permission.AUDIT_READ,
            Permission.FLEET_READ,
            Permission.FLEET_MANAGE,
            Permission.DEVICES_READ,
            Permission.DEVICES_MANAGE,
            Permission.TRACKING_READ,
            Permission.TRIPS_READ,
            Permission.GEOFENCES_READ,
            Permission.GEOFENCES_MANAGE,
            Permission.ALERTS_READ,
            Permission.ALERTS_MANAGE,
        }
    ),
    OrganizationRole.FLEET_MANAGER: frozenset(
        {
            Permission.ORG_READ,
            Permission.MEMBERS_READ,
            Permission.FLEET_READ,
            Permission.FLEET_MANAGE,
            Permission.DEVICES_READ,
            Permission.DEVICES_MANAGE,
            Permission.TRACKING_READ,
            Permission.TRIPS_READ,
            Permission.GEOFENCES_READ,
            Permission.GEOFENCES_MANAGE,
            Permission.ALERTS_READ,
            Permission.ALERTS_MANAGE,
        }
    ),
    OrganizationRole.DRIVER: frozenset(
        {
            Permission.ORG_READ,
            Permission.FLEET_READ,
            Permission.TRACKING_READ,
            Permission.TRIPS_READ,
            Permission.ALERTS_READ,
        }
    ),
}

PLATFORM_SUPER_ADMIN_PERMISSIONS: frozenset[Permission] = frozenset(Permission)


def resolve_permissions(
    is_platform_super_admin: bool,
    role: OrganizationRole | None,
) -> frozenset[Permission]:
    if is_platform_super_admin:
        return PLATFORM_SUPER_ADMIN_PERMISSIONS
    if role is None:
        return frozenset()
    return ROLE_PERMISSIONS.get(role, frozenset())
