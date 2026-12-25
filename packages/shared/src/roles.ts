export type OrganizationRole = "org_admin" | "fleet_manager" | "driver";

export type PlatformRole = "platform_super_admin" | OrganizationRole;

export const ROLE_LABELS: Record<PlatformRole, string> = {
  platform_super_admin: "Platform Super Admin",
  org_admin: "Organization Admin",
  fleet_manager: "Fleet Manager",
  driver: "Driver",
};

export const ORGANIZATION_ROLES: readonly OrganizationRole[] = [
  "org_admin",
  "fleet_manager",
  "driver",
] as const;
