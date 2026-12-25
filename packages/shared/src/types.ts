import type { OrganizationRole } from "./roles";

export type AccountStatus = "active" | "suspended" | "pending";
export type OrganizationStatus = "active" | "suspended" | "archived";
export type MembershipStatus = "active" | "invited" | "suspended";

export interface User {
  id: string;
  full_name: string;
  email: string;
  phone_number: string | null;
  status: AccountStatus;
  is_platform_super_admin: boolean;
  created_at: string;
  updated_at: string;
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  status: OrganizationStatus;
  role: OrganizationRole;
  membership_status: MembershipStatus;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  contact_email: string | null;
  contact_phone: string | null;
  status: OrganizationStatus;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMember {
  id: string;
  user_id: string;
  organization_id: string;
  full_name: string;
  email: string;
  phone_number: string | null;
  role: OrganizationRole;
  status: MembershipStatus;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface CurrentUserResponse {
  user: User;
  organizations: OrganizationSummary[];
}

export interface ApiErrorResponse {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}
