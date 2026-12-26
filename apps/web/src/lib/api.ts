import type {
  AlertItem,
  ApiErrorResponse,
  AuthTokenResponse,
  CurrentUserResponse,
  Driver,
  FleetOverview,
  FuelType,
  Geofence,
  GeofenceGeometryType,
  GpsDevice,
  LiveVehicleStatus,
  Organization,
  OrganizationMember,
  OrganizationRole,
  OrganizationSummary,
  Trip,
  TripDetail,
  Vehicle,
  VehicleType,
} from "@fleetpilot/shared";

export const API_BASE_URL =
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

  getFleetOverview(orgId: string) {
    return request<FleetOverview>(`/api/v1/organizations/${orgId}/fleet/overview`);
  },

  listVehicles(orgId: string, search?: string) {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    return request<Vehicle[]>(`/api/v1/organizations/${orgId}/vehicles${qs}`);
  },

  createVehicle(
    orgId: string,
    payload: {
      registration_number: string;
      name: string;
      vehicle_type: VehicleType;
      manufacturer?: string;
      model?: string;
      manufacturing_year?: number;
      fuel_type: FuelType;
    }
  ) {
    return request<Vehicle>(`/api/v1/organizations/${orgId}/vehicles`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateVehicle(
    orgId: string,
    vehicleId: string,
    payload: {
      name?: string;
      registration_number?: string;
      vehicle_type?: VehicleType;
      fuel_type?: FuelType;
      status?: "active" | "inactive" | "maintenance" | "archived";
    }
  ) {
    return request<Vehicle>(`/api/v1/organizations/${orgId}/vehicles/${vehicleId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  archiveVehicle(orgId: string, vehicleId: string) {
    return request<Vehicle>(`/api/v1/organizations/${orgId}/vehicles/${vehicleId}`, {
      method: "DELETE",
    });
  },

  listDrivers(orgId: string) {
    return request<Driver[]>(`/api/v1/organizations/${orgId}/drivers`);
  },

  createDriver(
    orgId: string,
    payload: {
      full_name: string;
      phone_number?: string;
      email?: string;
      licence_number?: string;
      licence_expiry_date?: string;
    }
  ) {
    return request<Driver>(`/api/v1/organizations/${orgId}/drivers`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  assignDriverVehicle(orgId: string, driverId: string, vehicleId: string | null) {
    return request<Driver>(`/api/v1/organizations/${orgId}/drivers/${driverId}/assign-vehicle`, {
      method: "POST",
      body: JSON.stringify({ vehicle_id: vehicleId }),
    });
  },

  archiveDriver(orgId: string, driverId: string) {
    return request<Driver>(`/api/v1/organizations/${orgId}/drivers/${driverId}`, {
      method: "DELETE",
    });
  },

  listDevices(orgId: string) {
    return request<GpsDevice[]>(`/api/v1/organizations/${orgId}/devices`);
  },

  registerDevice(orgId: string, payload: { name: string; unique_id: string; protocol?: string }) {
    return request<GpsDevice>(`/api/v1/organizations/${orgId}/devices`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  syncDevice(orgId: string, deviceId: string) {
    return request<GpsDevice>(`/api/v1/organizations/${orgId}/devices/${deviceId}/sync`, {
      method: "POST",
    });
  },

  assignDeviceVehicle(orgId: string, deviceId: string, vehicleId: string | null) {
    return request<GpsDevice>(
      `/api/v1/organizations/${orgId}/devices/${deviceId}/assign-vehicle`,
      {
        method: "POST",
        body: JSON.stringify({ vehicle_id: vehicleId }),
      }
    );
  },

  getLiveTracking(orgId: string) {
    return request<LiveVehicleStatus[]>(`/api/v1/organizations/${orgId}/tracking/live`);
  },

  listTrips(orgId: string, vehicleId?: string) {
    const qs = vehicleId ? `?vehicle_id=${encodeURIComponent(vehicleId)}` : "";
    return request<Trip[]>(`/api/v1/organizations/${orgId}/trips${qs}`);
  },

  detectTrips(orgId: string, payload: { vehicle_id: string; from_time: string; to_time: string }) {
    return request<Trip[]>(`/api/v1/organizations/${orgId}/trips/detect`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getTripDetail(orgId: string, tripId: string) {
    return request<TripDetail>(`/api/v1/organizations/${orgId}/trips/${tripId}`);
  },

  listGeofences(orgId: string) {
    return request<Geofence[]>(`/api/v1/organizations/${orgId}/geofences`);
  },

  createGeofence(
    orgId: string,
    payload: {
      name: string;
      geometry_type: GeofenceGeometryType;
      center_lat?: number;
      center_lon?: number;
      radius_m?: number;
      polygon_coordinates?: number[][];
    }
  ) {
    return request<Geofence>(`/api/v1/organizations/${orgId}/geofences`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  assignGeofenceVehicles(orgId: string, geofenceId: string, vehicleIds: string[]) {
    return request<Geofence>(`/api/v1/organizations/${orgId}/geofences/${geofenceId}/vehicles`, {
      method: "POST",
      body: JSON.stringify({ vehicle_ids: vehicleIds }),
    });
  },

  archiveGeofence(orgId: string, geofenceId: string) {
    return request<Geofence>(`/api/v1/organizations/${orgId}/geofences/${geofenceId}`, {
      method: "DELETE",
    });
  },

  listAlerts(orgId: string, status?: string) {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<AlertItem[]>(`/api/v1/organizations/${orgId}/alerts${qs}`);
  },

  acknowledgeAlert(orgId: string, alertId: string) {
    return request<AlertItem>(`/api/v1/organizations/${orgId}/alerts/${alertId}/acknowledge`, {
      method: "POST",
    });
  },

  resolveAlert(orgId: string, alertId: string) {
    return request<AlertItem>(`/api/v1/organizations/${orgId}/alerts/${alertId}/resolve`, {
      method: "POST",
    });
  },
};
