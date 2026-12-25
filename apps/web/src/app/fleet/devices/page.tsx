"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { GpsDevice, Vehicle } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { api, ApiError } from "@/lib/api";

export default function DevicesPage() {
  const { activeOrg } = useAuth();
  const [devices, setDevices] = useState<GpsDevice[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [uniqueId, setUniqueId] = useState("");
  const [protocol, setProtocol] = useState("osmand");
  const [submitting, setSubmitting] = useState(false);

  const loadAll = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      const [dList, vList] = await Promise.all([
        api.listDevices(activeOrg.id),
        api.listVehicles(activeOrg.id),
      ]);
      setDevices(dList);
      setVehicles(vList);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load GPS devices.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleRegister(e: FormEvent) {
    e.preventDefault();
    if (!activeOrg) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.registerDevice(activeOrg.id, {
        name,
        unique_id: uniqueId,
        protocol: protocol || undefined,
      });
      setName("");
      setUniqueId("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to register GPS device.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSync(deviceId: string) {
    if (!activeOrg) return;
    await api.syncDevice(activeOrg.id, deviceId);
    await loadAll();
  }

  async function handleMapVehicle(deviceId: string, vehicleId: string) {
    if (!activeOrg) return;
    await api.assignDeviceVehicle(activeOrg.id, deviceId, vehicleId || null);
    await loadAll();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">GPS Devices</h1>
          <p className="text-sm text-slate-500">
            Register hardware trackers, synchronize with Traccar, and map devices to vehicles.
          </p>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={handleRegister}
          className="rounded-lg border border-slate-200 bg-white p-5 grid gap-3 sm:grid-cols-4"
        >
          <input
            required
            placeholder="Device name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            placeholder="Unique ID / IMEI"
            value={uniqueId}
            onChange={(e) => setUniqueId(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm font-mono"
          />
          <input
            placeholder="Protocol (e.g. osmand, teltonika)"
            value={protocol}
            onChange={(e) => setProtocol(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Registering..." : "Register device"}
          </button>
        </form>

        <div className="rounded-lg border border-slate-200 bg-white overflow-x-auto">
          {loading ? (
            <p className="p-6 text-sm text-slate-500">Loading GPS devices...</p>
          ) : devices.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No GPS devices registered yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <th className="p-3">Device</th>
                  <th className="p-3">Unique ID</th>
                  <th className="p-3">Traccar ID</th>
                  <th className="p-3">Mapped Vehicle</th>
                  <th className="p-3">Sync Status</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {devices.map((d) => (
                  <tr key={d.id}>
                    <td className="p-3 font-medium text-slate-900">{d.name}</td>
                    <td className="p-3 font-mono text-xs text-slate-700">{d.unique_id}</td>
                    <td className="p-3 font-mono text-xs text-slate-600">
                      {d.traccar_device_id ?? "—"}
                    </td>
                    <td className="p-3">
                      <select
                        aria-label={`Map vehicle for ${d.name}`}
                        value={d.vehicle_id || ""}
                        onChange={(e) => void handleMapVehicle(d.id, e.target.value)}
                        className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      >
                        <option value="">Unmapped</option>
                        {vehicles.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.registration_number} — {v.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="p-3">
                      <Badge
                        variant={
                          d.sync_status === "synced"
                            ? "green"
                            : d.sync_status === "failed"
                            ? "red"
                            : "amber"
                        }
                      >
                        {d.sync_status}
                      </Badge>
                    </td>
                    <td className="p-3 text-right">
                      <button
                        type="button"
                        onClick={() => void handleSync(d.id)}
                        className="text-xs font-medium text-blue-700 hover:underline cursor-pointer"
                      >
                        Re-sync
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </AppShell>
  );
}
