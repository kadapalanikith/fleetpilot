"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { FreshnessStatus, LiveVehicleStatus } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { FleetMap, type MapMarkerItem } from "@/components/FleetMap";
import { Badge } from "@/components/ui/Badge";
import { API_BASE_URL, api } from "@/lib/api";

const FRESHNESS_COLORS: Record<FreshnessStatus, string> = {
  live: "#16a34a",
  delayed: "#d97706",
  stale: "#ea580c",
  offline: "#64748b",
};

const FRESHNESS_BADGE: Record<FreshnessStatus, "green" | "amber" | "red" | "neutral"> = {
  live: "green",
  delayed: "amber",
  stale: "red",
  offline: "neutral",
};

export default function LiveTrackingPage() {
  const { activeOrg } = useAuth();
  const [vehicles, setVehicles] = useState<LiveVehicleStatus[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [wsStatus, setWsStatus] = useState<"connecting" | "connected" | "disconnected">(
    "disconnected"
  );
  const [loading, setLoading] = useState(true);

  const loadLive = useCallback(async (orgId: string) => {
    setLoading(true);
    try {
      setVehicles(await api.getLiveTracking(orgId));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!activeOrg) return;
    void loadLive(activeOrg.id);

    const wsBase = API_BASE_URL.replace(/^http/, "ws");
    let ws: WebSocket | null = null;
    let closed = false;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (closed) return;
      setWsStatus("connecting");
      ws = new WebSocket(`${wsBase}/api/v1/organizations/${activeOrg.id}/tracking/ws`);
      ws.onopen = () => setWsStatus("connected");
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(String(evt.data)) as Record<string, unknown>;
          if (msg.type === "position_update" && typeof msg.vehicle_id === "string") {
            setVehicles((prev) =>
              prev.map((v) =>
                v.vehicle_id === msg.vehicle_id
                  ? {
                      ...v,
                      latitude: Number(msg.latitude),
                      longitude: Number(msg.longitude),
                      speed_kmh: Number(msg.speed_kmh),
                      course_deg: Number(msg.course_deg),
                      gps_time: String(msg.gps_time),
                      freshness: msg.freshness as FreshnessStatus,
                      movement_status: msg.movement_status as LiveVehicleStatus["movement_status"],
                    }
                  : v
              )
            );
          }
        } catch {
          // Ignore malformed frames
        }
      };
      ws.onclose = () => {
        setWsStatus("disconnected");
        if (!closed) {
          reconnectTimer = setTimeout(connect, 4000);
        }
      };
    };

    connect();
    return () => {
      closed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [activeOrg, loadLive]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return vehicles;
    return vehicles.filter(
      (v) =>
        v.vehicle_name.toLowerCase().includes(q) ||
        v.registration_number.toLowerCase().includes(q)
    );
  }, [vehicles, search]);

  const markers: MapMarkerItem[] = useMemo(
    () =>
      filtered
        .filter((v) => v.latitude !== null && v.longitude !== null)
        .map((v) => ({
          id: v.vehicle_id,
          label: `${v.vehicle_name} (${v.registration_number})`,
          sublabel: `${v.speed_kmh?.toFixed(1) ?? 0} km/h · ${v.freshness}`,
          latitude: v.latitude as number,
          longitude: v.longitude as number,
          color: FRESHNESS_COLORS[v.freshness],
          selected: v.vehicle_id === selectedId,
        })),
    [filtered, selectedId]
  );

  const selected = vehicles.find((v) => v.vehicle_id === selectedId) ?? null;

  return (
    <AppShell>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Live GPS Tracking</h1>
            <p className="text-sm text-slate-500">
              Real-time vehicle locations with communication freshness and movement indicators.
            </p>
          </div>
          <Badge variant={wsStatus === "connected" ? "green" : "amber"}>
            Stream: {wsStatus}
          </Badge>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-3 max-h-[560px] flex flex-col">
            <input
              type="search"
              placeholder="Filter vehicles..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            />
            <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
              {loading ? (
                <p className="py-4 text-sm text-slate-500">Loading fleet positions...</p>
              ) : filtered.length === 0 ? (
                <p className="py-4 text-sm text-slate-500">No vehicles available.</p>
              ) : (
                filtered.map((v) => (
                  <button
                    key={v.vehicle_id}
                    type="button"
                    onClick={() => setSelectedId(v.vehicle_id)}
                    className={`w-full text-left py-2.5 px-2 rounded-md transition-colors cursor-pointer ${
                      v.vehicle_id === selectedId ? "bg-blue-50" : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-slate-900 truncate">
                        {v.vehicle_name}
                      </p>
                      <Badge variant={FRESHNESS_BADGE[v.freshness]}>{v.freshness}</Badge>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5 font-mono">
                      {v.registration_number} · {v.movement_status}
                      {v.speed_kmh !== null ? ` · ${v.speed_kmh.toFixed(1)} km/h` : ""}
                    </p>
                  </button>
                ))
              )}
            </div>
          </div>

          <div className="lg:col-span-2 space-y-3">
            <FleetMap markers={markers} onSelectMarker={setSelectedId} heightClass="h-[460px]" />
            {selected && (
              <div className="rounded-lg border border-slate-200 bg-white p-4 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    {selected.vehicle_name} ({selected.registration_number})
                  </p>
                  <p className="text-xs text-slate-500">
                    Driver: {selected.driver_name || "Unassigned"} · Last GPS:{" "}
                    {selected.gps_time ? new Date(selected.gps_time).toLocaleString() : "No fix"}
                  </p>
                </div>
                <div className="flex items-center gap-2 text-xs font-mono text-slate-700">
                  <span>
                    {selected.latitude !== null
                      ? `${selected.latitude.toFixed(5)}, ${selected.longitude?.toFixed(5)}`
                      : "No coordinates"}
                  </span>
                  <Badge variant="blue">{selected.speed_kmh?.toFixed(1) ?? 0} km/h</Badge>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
