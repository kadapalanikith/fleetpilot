"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { Trip, TripDetail, Vehicle } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { FleetMap, type MapMarkerItem } from "@/components/FleetMap";
import { Badge } from "@/components/ui/Badge";
import { api } from "@/lib/api";

export default function TripsPage() {
  const { activeOrg } = useAuth();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [trips, setTrips] = useState<Trip[]>([]);
  const [selectedTrip, setSelectedTrip] = useState<TripDetail | null>(null);
  const [playbackIdx, setPlaybackIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadTrips = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    try {
      const [vList, tList] = await Promise.all([
        api.listVehicles(activeOrg.id),
        api.listTrips(activeOrg.id, selectedVehicleId || undefined),
      ]);
      setVehicles(vList);
      setTrips(tList);
    } finally {
      setLoading(false);
    }
  }, [activeOrg, selectedVehicleId]);

  useEffect(() => {
    void loadTrips();
  }, [loadTrips]);

  useEffect(() => {
    if (!playing || !selectedTrip || selectedTrip.route_points.length === 0) return;
    const timer = setInterval(() => {
      setPlaybackIdx((prev) => {
        if (prev >= selectedTrip.route_points.length - 1) {
          setPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 600);
    return () => clearInterval(timer);
  }, [playing, selectedTrip]);

  async function handleOpenTrip(tripId: string) {
    if (!activeOrg) return;
    setPlaying(false);
    setPlaybackIdx(0);
    const detail = await api.getTripDetail(activeOrg.id, tripId);
    setSelectedTrip(detail);
  }

  async function handleDetectLast24h() {
    if (!activeOrg || !selectedVehicleId) return;
    const now = new Date();
    const from = new Date(now.getTime() - 24 * 60 * 60 * 1000);
    await api.detectTrips(activeOrg.id, {
      vehicle_id: selectedVehicleId,
      from_time: from.toISOString(),
      to_time: now.toISOString(),
    });
    await loadTrips();
  }

  const currentPoint = selectedTrip?.route_points[playbackIdx] ?? null;
  const routePath = useMemo<[number, number][]>(
    () => selectedTrip?.route_points.map((p) => [p.longitude, p.latitude]) ?? [],
    [selectedTrip]
  );
  const playbackMarkers = useMemo<MapMarkerItem[]>(
    () =>
      currentPoint
        ? [
            {
              id: currentPoint.id,
              label: `Playback (${currentPoint.speed_kmh.toFixed(1)} km/h)`,
              sublabel: new Date(currentPoint.gps_time).toLocaleTimeString(),
              latitude: currentPoint.latitude,
              longitude: currentPoint.longitude,
              color: "#1d4ed8",
              selected: true,
            },
          ]
        : [],
    [currentPoint]
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Trips & Route Playback</h1>
            <p className="text-sm text-slate-500">
              Historical trips detected from valid GPS telemetry, separate from live tracking.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={selectedVehicleId}
              onChange={(e) => setSelectedVehicleId(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All vehicles</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.registration_number} — {v.name}
                </option>
              ))}
            </select>
            {selectedVehicleId && (
              <button
                type="button"
                onClick={() => void handleDetectLast24h()}
                className="rounded-md bg-blue-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-800 cursor-pointer"
              >
                Detect last 24h
              </button>
            )}
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-2 max-h-[540px] overflow-y-auto">
            {loading ? (
              <p className="text-sm text-slate-500">Loading trips...</p>
            ) : trips.length === 0 ? (
              <p className="text-sm text-slate-500">
                No trips recorded yet. Select a vehicle and detect trips from historical GPS data.
              </p>
            ) : (
              trips.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => void handleOpenTrip(t.id)}
                  className={`w-full text-left rounded-md border p-3 transition-colors cursor-pointer ${
                    selectedTrip?.trip.id === t.id
                      ? "border-blue-600 bg-blue-50"
                      : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-slate-900">
                      {t.distance_km.toFixed(2)} km
                    </span>
                    <Badge variant="blue">{Math.round(t.duration_seconds / 60)} min</Badge>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {new Date(t.start_time).toLocaleString()}
                  </p>
                  <p className="text-xs text-slate-600 mt-0.5">
                    Max {t.max_speed_kmh.toFixed(1)} km/h · Avg {t.avg_speed_kmh.toFixed(1)} km/h
                  </p>
                </button>
              ))
            )}
          </div>

          <div className="lg:col-span-2 space-y-3">
            <FleetMap markers={playbackMarkers} routePath={routePath} heightClass="h-[420px]" />
            {selectedTrip && (
              <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
                <div className="flex items-center justify-between gap-3">
                  <button
                    type="button"
                    onClick={() => setPlaying((p) => !p)}
                    className="rounded-md bg-blue-700 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-800 cursor-pointer"
                  >
                    {playing ? "Pause" : "Play route"}
                  </button>
                  <input
                    type="range"
                    min={0}
                    max={Math.max(0, selectedTrip.route_points.length - 1)}
                    value={playbackIdx}
                    onChange={(e) => setPlaybackIdx(Number(e.target.value))}
                    className="flex-1"
                  />
                  <span className="text-xs font-mono text-slate-600">
                    {playbackIdx + 1}/{selectedTrip.route_points.length}
                  </span>
                </div>
                {currentPoint && (
                  <p className="text-xs text-slate-600 font-mono">
                    Time: {new Date(currentPoint.gps_time).toLocaleString()} · Speed:{" "}
                    {currentPoint.speed_kmh.toFixed(1)} km/h · Pos:{" "}
                    {currentPoint.latitude.toFixed(5)}, {currentPoint.longitude.toFixed(5)}
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
