import type {
  ApiErrorResponse,
  AuthTokenResponse,
  CurrentUserResponse,
  Organization,
  OrganizationMember,
  OrganizationRole,
  OrganizationSummary,
} from "@fleetpilot/shared";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  retryOnUnauthorized = true
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (response.status === 401 && retryOnUnauthorized && !path.startsWith("/api/v1/auth/")) {
    const refreshRes = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    if (refreshRes.ok) {
      return request<T>(path, options, false);
    }
  }

  if (!response.ok) {
    let parsed: ApiErrorResponse | null = null;
    try {
      parsed = (await response.json()) as ApiErrorResponse;
    } catch {
      // Non-JSON response
    }
    throw new ApiError(
      response.status,
      parsed?.error?.code || "request_failed",
      parsed?.error?.message || `Request failed with status ${response.status}`,
      parsed?.error?.details
    );
  }

  return (await response.json()) as T;
}

export const api = {
  register(payload: {
    full_name: string;
    email: string;
    phone_number?: string;
    password: string;
  }) {
    return request<AuthTokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  login(payload: { email: string; password: string }) {
    return request<AuthTokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  logout() {
    return request<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },

  me() {
    return request<CurrentUserResponse>("/api/v1/auth/me", { method: "GET" });
  },

  listOrganizations() {
    return request<OrganizationSummary[]>("/api/v1/organizations", { method: "GET" });
  },

  createOrganization(payload: {
    name: string;
    slug: string;
    contact_email?: string;
    contact_phone?: string;
  }) {
    return request<Organization>("/api/v1/organizations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getOrganization(organizationId: string) {
    return request<Organization>(`/api/v1/organizations/${organizationId}`, {
      method: "GET",
    });
  },

  listOrganizationMembers(organizationId: string) {
    return request<OrganizationMember[]>(
      `/api/v1/organizations/${organizationId}/members`,
      { method: "GET" }
    );
  },

  addOrganizationMember(
    organizationId: string,
    payload: { email: string; role: OrganizationRole }
  ) {
    return request<OrganizationMember>(
      `/api/v1/organizations/${organizationId}/members`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },
};
