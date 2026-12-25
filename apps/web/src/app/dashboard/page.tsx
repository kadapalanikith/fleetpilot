"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Shield, Users } from "lucide-react";
import {
  ORGANIZATION_ROLES,
  ROLE_LABELS,
  type FleetOverview,
  type Organization,
  type OrganizationMember,
  type OrganizationRole,
} from "@fleetpilot/shared";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { api, ApiError } from "@/lib/api";

export default function DashboardPage() {
  const { user, activeOrg } = useAuth();

  const [overview, setOverview] = useState<FleetOverview | null>(null);
  const [orgDetail, setOrgDetail] = useState<Organization | null>(null);
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [membersError, setMembersError] = useState<string | null>(null);
  const [loadingData, setLoadingData] = useState(false);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<OrganizationRole>("fleet_manager");
  const [inviteMessage, setInviteMessage] = useState<{ type: "ok" | "err"; text: string } | null>(
    null
  );
  const [inviting, setInviting] = useState(false);

  const loadData = useCallback(async (orgId: string) => {
    setLoadingData(true);
    setMembersError(null);
    try {
      const [detail, fleetStats] = await Promise.all([
        api.getOrganization(orgId),
        api.getFleetOverview(orgId),
      ]);
      setOrgDetail(detail);
      setOverview(fleetStats);
      try {
        setMembers(await api.listOrganizationMembers(orgId));
      } catch (err) {
        setMembers([]);
        setMembersError(
          err instanceof ApiError && err.status === 403
            ? "Your role does not include permission to view organization members."
            : "Could not load organization members."
        );
      }
    } finally {
      setLoadingData(false);
    }
  }, []);

  useEffect(() => {
    if (activeOrg) void loadData(activeOrg.id);
  }, [activeOrg, loadData]);

  async function handleAddMember(e: FormEvent) {
    e.preventDefault();
    if (!activeOrg) return;
    setInviteMessage(null);
    setInviting(true);
    try {
      await api.addOrganizationMember(activeOrg.id, { email: inviteEmail, role: inviteRole });
      setInviteEmail("");
      setInviteMessage({ type: "ok", text: "Member added to organization." });
      await loadData(activeOrg.id);
    } catch (err) {
      setInviteMessage({
        type: "err",
        text: err instanceof ApiError ? err.message : "Failed to add member.",
      });
    } finally {
      setInviting(false);
    }
  }

  const canManageMembers =
    activeOrg?.role === "org_admin" || Boolean(user?.is_platform_super_admin);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-slate-900">
              {orgDetail?.name || activeOrg?.name}
            </h1>
            <p className="text-sm text-slate-500">
              Fleet operations overview · slug: <span className="font-mono">{activeOrg?.slug}</span>
            </p>
          </div>
          {activeOrg && (
            <div className="flex items-center gap-2">
              <Badge variant="blue">{ROLE_LABELS[activeOrg.role]}</Badge>
              <Badge variant="green">{orgDetail?.status || activeOrg.status}</Badge>
            </div>
          )}
        </div>

        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: "Total Vehicles", value: overview?.total_vehicles ?? "—" },
            { label: "Active Vehicles", value: overview?.active_vehicles ?? "—" },
            { label: "Recent GPS (15m)", value: overview?.vehicles_with_recent_gps ?? "—" },
            { label: "Total Drivers", value: overview?.total_drivers ?? "—" },
            {
              label: "Synced Devices",
              value: overview ? `${overview.synced_devices}/${overview.total_devices}` : "—",
            },
          ].map((stat) => (
            <div key={stat.label} className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs font-medium text-slate-500">{stat.label}</p>
              <p className="mt-1.5 text-2xl font-semibold text-slate-900">{stat.value}</p>
            </div>
          ))}
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-6">
          <div className="grid gap-4 md:grid-cols-3">
            <div className="min-w-0">
              <p className="text-xs font-medium text-slate-500">Contact email</p>
              <p className="mt-1 text-sm text-slate-900 break-all">
                {orgDetail?.contact_email || "—"}
              </p>
            </div>
            <div className="min-w-0">
              <p className="text-xs font-medium text-slate-500">Contact phone</p>
              <p className="mt-1 text-sm text-slate-900">{orgDetail?.contact_phone || "—"}</p>
            </div>
            <div className="min-w-0">
              <p className="text-xs font-medium text-slate-500">Tenant ID</p>
              <p className="mt-1 text-xs font-mono text-slate-700 break-all">{activeOrg?.id}</p>
            </div>
          </div>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-6">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <Users className="h-5 w-5 text-slate-600" />
              <h2 className="text-base font-semibold text-slate-900">Organization Members</h2>
            </div>
            <span className="text-xs text-slate-500">
              {loadingData ? "Refreshing..." : `${members.length} member(s)`}
            </span>
          </div>

          {membersError ? (
            <div className="mt-4 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900 flex items-center gap-2">
              <Shield className="h-4 w-4 shrink-0" />
              <span>{membersError}</span>
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 pr-4">Name</th>
                    <th className="py-2.5 pr-4">Email</th>
                    <th className="py-2.5 pr-4">Role</th>
                    <th className="py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td className="py-3 pr-4 font-medium text-slate-900">{member.full_name}</td>
                      <td className="py-3 pr-4 text-slate-600">{member.email}</td>
                      <td className="py-3 pr-4">
                        <Badge variant="blue">{ROLE_LABELS[member.role]}</Badge>
                      </td>
                      <td className="py-3">
                        <Badge variant={member.status === "active" ? "green" : "amber"}>
                          {member.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {canManageMembers && (
            <form
              onSubmit={handleAddMember}
              className="mt-6 border-t border-slate-200 pt-5 flex flex-col sm:flex-row gap-3"
            >
              <input
                type="email"
                required
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                placeholder="Existing user email to add..."
                className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
              />
              <select
                aria-label="Member role"
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value as OrganizationRole)}
                className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
              >
                {ORGANIZATION_ROLES.map((role) => (
                  <option key={role} value={role}>
                    {ROLE_LABELS[role]}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={inviting}
                className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60 cursor-pointer"
              >
                {inviting ? "Adding..." : "Add member"}
              </button>
            </form>
          )}

          {inviteMessage && (
            <p
              className={`mt-3 text-sm ${
                inviteMessage.type === "ok" ? "text-emerald-700" : "text-red-700"
              }`}
            >
              {inviteMessage.text}
            </p>
          )}
        </section>
      </div>
    </AppShell>
  );
}
