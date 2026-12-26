"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { Geofence, GeofenceGeometryType, Vehicle } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { api, ApiError } from "@/lib/api";

export default function GeofencesPage() {
  const { activeOrg } = useAuth();
  const [geofences, setGeofences] = useState<Geofence[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [geometryType, setGeometryType] = useState<GeofenceGeometryType>("circle");
  const [name, setName] = useState("");
  const [lat, setLat] = useState("37.7749");
  const [lon, setLon] = useState("-122.4194");
  const [radiusM, setRadiusM] = useState("500");
  const [polygonText, setPolygonText] = useState(
    "37.770,-122.425\n37.780,-122.425\n37.780,-122.410\n37.770,-122.410"
  );
  const [submitting, setSubmitting] = useState(false);

  const loadAll = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    try {
      const [gList, vList] = await Promise.all([
        api.listGeofences(activeOrg.id),
        api.listVehicles(activeOrg.id),
      ]);
      setGeofences(gList);
      setVehicles(vList);
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!activeOrg) return;
    setError(null);
    setSubmitting(true);
    try {
      if (geometryType === "circle") {
        await api.createGeofence(activeOrg.id, {
          name,
          geometry_type: "circle",
          center_lat: Number(lat),
          center_lon: Number(lon),
          radius_m: Number(radiusM),
        });
      } else {
        const coords = polygonText
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .map((line) => line.split(",").map((n) => Number(n.trim())));
        await api.createGeofence(activeOrg.id, {
          name,
          geometry_type: "polygon",
          polygon_coordinates: coords,
        });
      }
      setName("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create geofence.");
    } finally {
      setSubmitting(false);
    }
  }

  async function toggleVehicle(gf: Geofence, vehicleId: string) {
    if (!activeOrg) return;
    const exists = gf.vehicle_ids.includes(vehicleId);
    const next = exists
      ? gf.vehicle_ids.filter((id) => id !== vehicleId)
      : [...gf.vehicle_ids, vehicleId];
    await api.assignGeofenceVehicles(activeOrg.id, gf.id, next);
    await loadAll();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Geofences</h1>
          <p className="text-sm text-slate-500">
            Define circular or polygon boundaries and assign vehicles for entry/exit monitoring.
          </p>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={handleCreate}
          className="rounded-lg border border-slate-200 bg-white p-5 space-y-3"
        >
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              required
              placeholder="Geofence name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              aria-label="Geofence geometry type"
              value={geometryType}
              onChange={(e) => setGeometryType(e.target.value as GeofenceGeometryType)}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="circle">Circle</option>
              <option value="polygon">Polygon</option>
            </select>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60 cursor-pointer"
            >
              {submitting ? "Creating..." : `Create ${geometryType}`}
            </button>
          </div>

          {geometryType === "circle" ? (
            <div className="grid gap-3 sm:grid-cols-3">
              <input
                required
                type="number"
                step="any"
                placeholder="Center Lat"
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                className="rounded-md border border-slate-300 px-3 py-2 text-sm font-mono"
              />
              <input
                required
                type="number"
                step="any"
                placeholder="Center Lon"
                value={lon}
                onChange={(e) => setLon(e.target.value)}
                className="rounded-md border border-slate-300 px-3 py-2 text-sm font-mono"
              />
              <input
                required
                type="number"
                min={15}
                placeholder="Radius (m)"
                value={radiusM}
                onChange={(e) => setRadiusM(e.target.value)}
                className="rounded-md border border-slate-300 px-3 py-2 text-sm font-mono"
              />
            </div>
          ) : (
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Polygon vertices (one `lat,lon` pair per line, minimum 3 points)
              </label>
              <textarea
                rows={4}
                required
                value={polygonText}
                onChange={(e) => setPolygonText(e.target.value)}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-xs font-mono"
              />
            </div>
          )}
        </form>

        <div className="space-y-3">
          {loading ? (
            <p className="text-sm text-slate-500">Loading geofences...</p>
          ) : geofences.length === 0 ? (
            <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
              No active geofences yet.
            </div>
          ) : (
            geofences.map((gf) => (
              <div
                key={gf.id}
                className="rounded-lg border border-slate-200 bg-white p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">{gf.name}</h2>
                    <p className="text-xs font-mono text-slate-500">
                      {gf.geometry_type === "circle"
                        ? `Circle (${gf.center_lat?.toFixed(4)}, ${gf.center_lon?.toFixed(4)}) · ${gf.radius_m}m`
                        : `Polygon (${gf.polygon_json?.length ?? 0} vertices)`}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="green">{gf.status}</Badge>
                    <button
                      type="button"
                      onClick={() =>
                        activeOrg && void api.archiveGeofence(activeOrg.id, gf.id).then(loadAll)
                      }
                      className="text-xs font-medium text-red-700 hover:underline cursor-pointer"
                    >
                      Archive
                    </button>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {vehicles.map((v) => {
                    const assigned = gf.vehicle_ids.includes(v.id);
                    return (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => void toggleVehicle(gf, v.id)}
                        className={`rounded-md border px-2.5 py-1 text-xs font-medium cursor-pointer ${
                          assigned
                            ? "border-blue-600 bg-blue-50 text-blue-700"
                            : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50"
                        }`}
                      >
                        {assigned ? "✓ " : "+ "}
                        {v.registration_number}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
