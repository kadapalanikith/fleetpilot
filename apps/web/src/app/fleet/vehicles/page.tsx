"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { FuelType, Vehicle, VehicleStatus, VehicleType } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { api, ApiError } from "@/lib/api";

export default function VehiclesPage() {
  const { activeOrg } = useAuth();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [reg, setReg] = useState("");
  const [name, setName] = useState("");
  const [vehicleType, setVehicleType] = useState<VehicleType>("truck");
  const [fuelType, setFuelType] = useState<FuelType>("diesel");
  const [manufacturer, setManufacturer] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editStatus, setEditStatus] = useState<VehicleStatus>("active");

  const loadVehicles = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      const list = await api.listVehicles(activeOrg.id, search || undefined);
      setVehicles(typeFilter ? list.filter((v) => v.vehicle_type === typeFilter) : list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load vehicles.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg, search, typeFilter]);

  useEffect(() => {
    void loadVehicles();
  }, [loadVehicles]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!activeOrg) return;
    setError(null);
    setSubmitting(true);
    try {
      await api.createVehicle(activeOrg.id, {
        registration_number: reg,
        name,
        vehicle_type: vehicleType,
        fuel_type: fuelType,
        manufacturer: manufacturer || undefined,
      });
      setReg("");
      setName("");
      setManufacturer("");
      await loadVehicles();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create vehicle.");
    } finally {
      setSubmitting(false);
    }
  }

  function startEdit(v: Vehicle) {
    setEditingId(v.id);
    setEditName(v.name);
    setEditStatus(v.status);
  }

  async function handleSaveEdit(vehicleId: string) {
    if (!activeOrg) return;
    setError(null);
    try {
      await api.updateVehicle(activeOrg.id, vehicleId, {
        name: editName,
        status: editStatus,
      });
      setEditingId(null);
      await loadVehicles();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update vehicle.");
    }
  }

  async function handleArchive(vehicleId: string) {
    if (!activeOrg) return;
    await api.archiveVehicle(activeOrg.id, vehicleId);
    await loadVehicles();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Vehicles</h1>
            <p className="text-sm text-slate-500">
              Manage fleet vehicles, assignments, and GPS hardware.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search registration or name..."
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm w-60"
            />
            <select
              aria-label="Filter by vehicle type"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All types</option>
              <option value="truck">Truck</option>
              <option value="van">Van</option>
              <option value="car">Car</option>
              <option value="bus">Bus</option>
              <option value="motorcycle">Motorcycle</option>
            </select>
          </div>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={handleCreate}
          className="rounded-lg border border-slate-200 bg-white p-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-6"
        >
          <input
            required
            placeholder="Registration (e.g. TX-4012)"
            value={reg}
            onChange={(e) => setReg(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            placeholder="Vehicle name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            aria-label="Vehicle type"
            value={vehicleType}
            onChange={(e) => setVehicleType(e.target.value as VehicleType)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="truck">Truck</option>
            <option value="van">Van</option>
            <option value="car">Car</option>
            <option value="bus">Bus</option>
            <option value="motorcycle">Motorcycle</option>
            <option value="other">Other</option>
          </select>
          <select
            aria-label="Fuel type"
            value={fuelType}
            onChange={(e) => setFuelType(e.target.value as FuelType)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="diesel">Diesel</option>
            <option value="petrol">Petrol</option>
            <option value="electric">Electric</option>
            <option value="hybrid">Hybrid</option>
            <option value="cng">CNG</option>
          </select>
          <input
            placeholder="Make / Model"
            value={manufacturer}
            onChange={(e) => setManufacturer(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Adding..." : "Add vehicle"}
          </button>
        </form>

        <div className="rounded-lg border border-slate-200 bg-white overflow-x-auto">
          {loading ? (
            <p className="p-6 text-sm text-slate-500">Loading vehicles...</p>
          ) : vehicles.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No vehicles registered yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <th className="p-3">Registration</th>
                  <th className="p-3">Name</th>
                  <th className="p-3">Type / Fuel</th>
                  <th className="p-3">Driver</th>
                  <th className="p-3">GPS Device</th>
                  <th className="p-3">Status</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {vehicles.map((v) => (
                  <tr key={v.id}>
                    <td className="p-3 font-mono font-medium text-slate-900">
                      {v.registration_number}
                    </td>
                    <td className="p-3 text-slate-900">
                      {editingId === v.id ? (
                        <input
                          aria-label="Edit vehicle name"
                          value={editName}
                          onChange={(e) => setEditName(e.target.value)}
                          className="rounded border border-slate-300 px-2 py-1 text-sm w-44"
                        />
                      ) : (
                        v.name
                      )}
                    </td>
                    <td className="p-3 text-slate-600 capitalize">
                      {v.vehicle_type} · {v.fuel_type}
                    </td>
                    <td className="p-3 text-slate-600">
                      {v.assigned_driver?.full_name || "Unassigned"}
                    </td>
                    <td className="p-3 font-mono text-xs text-slate-600">
                      {v.gps_device ? v.gps_device.unique_id : "None"}
                    </td>
                    <td className="p-3">
                      {editingId === v.id ? (
                        <select
                          aria-label="Edit vehicle status"
                          value={editStatus}
                          onChange={(e) => setEditStatus(e.target.value as VehicleStatus)}
                          className="rounded border border-slate-300 px-2 py-1 text-xs"
                        >
                          <option value="active">active</option>
                          <option value="inactive">inactive</option>
                          <option value="maintenance">maintenance</option>
                        </select>
                      ) : (
                        <Badge variant={v.status === "active" ? "green" : "amber"}>
                          {v.status}
                        </Badge>
                      )}
                    </td>
                    <td className="p-3 text-right space-x-3">
                      {editingId === v.id ? (
                        <>
                          <button
                            type="button"
                            onClick={() => void handleSaveEdit(v.id)}
                            className="text-xs font-medium text-blue-700 hover:underline cursor-pointer"
                          >
                            Save
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
                            className="text-xs font-medium text-slate-600 hover:underline cursor-pointer"
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => startEdit(v)}
                            className="text-xs font-medium text-blue-700 hover:underline cursor-pointer"
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleArchive(v.id)}
                            className="text-xs font-medium text-red-700 hover:underline cursor-pointer"
                          >
                            Archive
                          </button>
                        </>
                      )}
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
