export type VehicleStatus = "active" | "inactive" | "maintenance" | "archived";
export type VehicleType = "truck" | "van" | "car" | "bus" | "motorcycle" | "other";
export type FuelType = "diesel" | "petrol" | "electric" | "hybrid" | "cng" | "other";
export type DriverEmploymentStatus = "active" | "inactive" | "archived";
export type DeviceStatus = "active" | "inactive";
export type DeviceSyncStatus = "pending" | "synced" | "failed";
export type FreshnessStatus = "live" | "delayed" | "stale" | "offline";
export type MovementStatus = "moving" | "stopped" | "unknown";
export type GeofenceGeometryType = "circle" | "polygon";
export type AlertType =
  | "geofence_entry"
  | "geofence_exit"
  | "unexpected_stop"
  | "excessive_idle"
  | "speed_threshold"
  | "communication_lost";
export type AlertSeverity = "info" | "warning" | "critical";
export type AlertStatus = "open" | "acknowledged" | "resolved";

export interface GpsDevice {
  id: string;
  organization_id: string;
  name: string;
  unique_id: string;
  traccar_device_id: number | null;
  protocol: string | null;
  status: DeviceStatus;
  sync_status: DeviceSyncStatus;
  last_sync_error: string | null;
  last_synced_at: string | null;
  last_communication_at: string | null;
  vehicle_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Driver {
  id: string;
  organization_id: string;
  full_name: string;
  phone_number: string | null;
  email: string | null;
  licence_number: string | null;
  licence_expiry_date: string | null;
  employment_status: DriverEmploymentStatus;
  assigned_vehicle_id: string | null;
  assigned_vehicle_registration: string | null;
  created_at: string;
  updated_at: string;
}

export interface Vehicle {
  id: string;
  organization_id: string;
  registration_number: string;
  name: string;
  vehicle_type: VehicleType;
  manufacturer: string | null;
  model: string | null;
  manufacturing_year: number | null;
  fuel_type: FuelType;
  status: VehicleStatus;
  assigned_driver_id: string | null;
  assigned_driver: {
    id: string;
    full_name: string;
    phone_number: string | null;
    employment_status: DriverEmploymentStatus;
  } | null;
  gps_device: {
    id: string;
    name: string;
    unique_id: string;
    traccar_device_id: number | null;
    status: DeviceStatus;
    sync_status: DeviceSyncStatus;
    last_communication_at: string | null;
  } | null;
  created_at: string;
  updated_at: string;
}

export interface FleetOverview {
  total_vehicles: number;
  active_vehicles: number;
  inactive_vehicles: number;
  vehicles_with_recent_gps: number;
  vehicles_without_recent_gps: number;
  total_drivers: number;
  assigned_vehicles: number;
  unassigned_vehicles: number;
  total_devices: number;
  synced_devices: number;
}

export interface LiveVehicleStatus {
  vehicle_id: string;
  vehicle_name: string;
  registration_number: string;
  vehicle_type: string;
  driver_name: string | null;
  gps_device_id: string | null;
  latitude: number | null;
  longitude: number | null;
  speed_kmh: number | null;
  course_deg: number | null;
  gps_time: string | null;
  freshness: FreshnessStatus;
  movement_status: MovementStatus;
}

export interface PositionPoint {
  id: string;
  gps_device_id: string;
  vehicle_id: string | null;
  latitude: number;
  longitude: number;
  altitude_m: number;
  speed_kmh: number;
  course_deg: number;
  valid: boolean;
  gps_time: string;
  server_time: string;
}

export interface Trip {
  id: string;
  organization_id: string;
  vehicle_id: string;
  gps_device_id: string | null;
  status: "in_progress" | "completed";
  start_time: string;
  end_time: string;
  start_lat: number;
  start_lon: number;
  end_lat: number;
  end_lon: number;
  distance_km: number;
  duration_seconds: number;
  max_speed_kmh: number;
  avg_speed_kmh: number;
  point_count: number;
}

export interface TripDetail {
  trip: Trip;
  route_points: PositionPoint[];
}

export interface Geofence {
  id: string;
  organization_id: string;
  name: string;
  geometry_type: GeofenceGeometryType;
  center_lat: number | null;
  center_lon: number | null;
  radius_m: number | null;
  polygon_json: number[][] | null;
  status: "active" | "archived";
  vehicle_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface AlertItem {
  id: string;
  organization_id: string;
  vehicle_id: string | null;
  gps_device_id: string | null;
  geofence_id: string | null;
  alert_type: AlertType;
  severity: AlertSeverity;
  title: string;
  description: string;
  event_time: string;
  status: AlertStatus;
  acknowledged_by_user_id: string | null;
  acknowledged_at: string | null;
  resolved_at: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}
