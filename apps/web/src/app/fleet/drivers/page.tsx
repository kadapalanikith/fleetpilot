"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { Driver, Vehicle } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { api, ApiError } from "@/lib/api";

export default function DriversPage() {
  const { activeOrg } = useAuth();
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [licence, setLicence] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadAll = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      const [dList, vList] = await Promise.all([
        api.listDrivers(activeOrg.id),
        api.listVehicles(activeOrg.id),
      ]);
      setDrivers(dList);
      setVehicles(vList);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load drivers.");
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
    setSubmitting(true);
    setError(null);
    try {
      await api.createDriver(activeOrg.id, {
        full_name: fullName,
        phone_number: phone || undefined,
        licence_number: licence || undefined,
      });
      setFullName("");
      setPhone("");
      setLicence("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create driver.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleAssign(driverId: string, vehicleId: string) {
    if (!activeOrg) return;
    await api.assignDriverVehicle(activeOrg.id, driverId, vehicleId || null);
    await loadAll();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Drivers</h1>
          <p className="text-sm text-slate-500">Manage organization drivers and vehicle assignments.</p>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={handleCreate}
          className="rounded-lg border border-slate-200 bg-white p-5 grid gap-3 sm:grid-cols-4"
        >
          <input
            required
            placeholder="Driver full name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            placeholder="Phone number"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            placeholder="Licence number"
            value={licence}
            onChange={(e) => setLicence(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Adding..." : "Add driver"}
          </button>
        </form>

        <div className="rounded-lg border border-slate-200 bg-white overflow-x-auto">
          {loading ? (
            <p className="p-6 text-sm text-slate-500">Loading drivers...</p>
          ) : drivers.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No drivers registered yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <th className="p-3">Full name</th>
                  <th className="p-3">Phone</th>
                  <th className="p-3">Licence</th>
                  <th className="p-3">Assigned Vehicle</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {drivers.map((d) => (
                  <tr key={d.id}>
                    <td className="p-3 font-medium text-slate-900">{d.full_name}</td>
                    <td className="p-3 text-slate-600">{d.phone_number || "—"}</td>
                    <td className="p-3 font-mono text-xs text-slate-600">{d.licence_number || "—"}</td>
                    <td className="p-3">
                      <select
                        aria-label={`Assign vehicle to ${d.full_name}`}
                        value={d.assigned_vehicle_id || ""}
                        onChange={(e) => void handleAssign(d.id, e.target.value)}
                        className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      >
                        <option value="">Unassigned</option>
                        {vehicles.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.registration_number} — {v.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="p-3">
                      <Badge variant={d.employment_status === "active" ? "green" : "amber"}>
                        {d.employment_status}
                      </Badge>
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
