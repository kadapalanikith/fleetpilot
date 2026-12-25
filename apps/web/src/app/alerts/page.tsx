"use client";

import { useCallback, useEffect, useState } from "react";
import type { AlertItem } from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { api } from "@/lib/api";

export default function AlertsPage() {
  const { activeOrg } = useAuth();
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const loadAlerts = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    try {
      setAlerts(await api.listAlerts(activeOrg.id, statusFilter || undefined));
    } finally {
      setLoading(false);
    }
  }, [activeOrg, statusFilter]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  async function handleAck(alertId: string) {
    if (!activeOrg) return;
    await api.acknowledgeAlert(activeOrg.id, alertId);
    await loadAlerts();
  }

  async function handleResolve(alertId: string) {
    if (!activeOrg) return;
    await api.resolveAlert(activeOrg.id, alertId);
    await loadAlerts();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Operational Alerts</h1>
            <p className="text-sm text-slate-500">
              Geofence entry/exit, speed threshold, and telemetry alerts with acknowledgement tracking.
            </p>
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="">All statuses</option>
            <option value="open">Open</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white divide-y divide-slate-100">
          {loading ? (
            <p className="p-6 text-sm text-slate-500">Loading alerts...</p>
          ) : alerts.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No operational alerts found.</p>
          ) : (
            alerts.map((a) => (
              <div key={a.id} className="p-4 flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Badge
                      variant={
                        a.severity === "critical"
                          ? "red"
                          : a.severity === "warning"
                          ? "amber"
                          : "blue"
                      }
                    >
                      {a.severity}
                    </Badge>
                    <span className="text-sm font-semibold text-slate-900">{a.title}</span>
                    <Badge variant={a.status === "resolved" ? "green" : "neutral"}>
                      {a.status}
                    </Badge>
                  </div>
                  <p className="text-sm text-slate-600">{a.description}</p>
                  <p className="text-xs text-slate-400 font-mono">
                    {new Date(a.event_time).toLocaleString()} · {a.alert_type}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {a.status === "open" && (
                    <button
                      type="button"
                      onClick={() => void handleAck(a.id)}
                      className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                    >
                      Acknowledge
                    </button>
                  )}
                  {a.status !== "resolved" && (
                    <button
                      type="button"
                      onClick={() => void handleResolve(a.id)}
                      className="rounded-md bg-blue-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-800 cursor-pointer"
                    >
                      Resolve
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
