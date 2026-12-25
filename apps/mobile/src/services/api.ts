import type {
  ApiErrorResponse,
  AuthTokenResponse,
  CurrentUserResponse,
  Organization,
} from "@fleetpilot/shared";
import { ENV } from "@/config/env";
import { tokenStorage } from "@/services/storage";

const BASE_URL = ENV.API_URL.replace(/\/$/, "");

export class MobileApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "MobileApiError";
    this.status = status;
    this.code = code;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  allowRefresh = true
): Promise<T> {
  const accessToken = await tokenStorage.getAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (accessToken && !headers.Authorization) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && allowRefresh && !path.startsWith("/api/v1/auth/")) {
    const refreshToken = await tokenStorage.getRefreshToken();
    if (refreshToken) {
      const refreshRes = await fetch(`${BASE_URL}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (refreshRes.ok) {
        const rotated = (await refreshRes.json()) as AuthTokenResponse;
        await tokenStorage.saveTokens(rotated.access_token, rotated.refresh_token);
        return request<T>(path, options, false);
      }
      await tokenStorage.clearTokens();
    }
  }

  if (!response.ok) {
    let parsed: ApiErrorResponse | null = null;
    try {
      parsed = (await response.json()) as ApiErrorResponse;
    } catch {
      // Non-JSON error body
    }
    throw new MobileApiError(
      response.status,
      parsed?.error?.code || "request_failed",
      parsed?.error?.message || `Request failed (${response.status})`
    );
  }

  return (await response.json()) as T;
}

export const mobileApi = {
  async register(payload: { full_name: string; email: string; password: string }) {
    const data = await request<AuthTokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    await tokenStorage.saveTokens(data.access_token, data.refresh_token);
    return data;
  },

  async login(payload: { email: string; password: string }) {
    const data = await request<AuthTokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    await tokenStorage.saveTokens(data.access_token, data.refresh_token);
    return data;
  },

  async logout() {
    const refreshToken = await tokenStorage.getRefreshToken();
    try {
      await request<{ message: string }>("/api/v1/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } finally {
      await tokenStorage.clearTokens();
    }
  },

  me() {
    return request<CurrentUserResponse>("/api/v1/auth/me", { method: "GET" });
  },

  createOrganization(payload: { name: string; slug: string }) {
    return request<Organization>("/api/v1/organizations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
