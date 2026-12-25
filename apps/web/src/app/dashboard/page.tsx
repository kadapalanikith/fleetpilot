"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, LogOut, Plus, Shield, Users } from "lucide-react";
import {
  ORGANIZATION_ROLES,
  ROLE_LABELS,
  type Organization,
  type OrganizationMember,
  type OrganizationRole,
} from "@fleetpilot/shared";
import { useAuth } from "@/components/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { BrandMark } from "@/components/ui/BrandMark";
import { api, ApiError } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const { user, organizations, activeOrg, loading, setActiveOrgId, logout } = useAuth();

  const [orgDetail, setOrgDetail] = useState<Organization | null>(null);
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [membersError, setMembersError] = useState<string | null>(null);
  const [fetchingOrg, setFetchingOrg] = useState(false);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<OrganizationRole>("fleet_manager");
  const [inviteMessage, setInviteMessage] = useState<{ type: "ok" | "err"; text: string } | null>(
    null
  );
  const [inviting, setInviting] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    } else if (!loading && user && organizations.length === 0) {
      router.replace("/onboarding");
    }
  }, [loading, user, organizations.length, router]);

  const loadOrganizationData = useCallback(async (orgId: string) => {
    setFetchingOrg(true);
    setMembersError(null);
    try {
      const detail = await api.getOrganization(orgId);
      setOrgDetail(detail);
      try {
        const list = await api.listOrganizationMembers(orgId);
        setMembers(list);
      } catch (err) {
        setMembers([]);
        if (err instanceof ApiError && err.status === 403) {
          setMembersError("Your role does not include permission to view organization members.");
        } else if (err instanceof ApiError) {
          setMembersError(err.message);
        } else {
          setMembersError("Could not load organization members.");
        }
      }
    } finally {
      setFetchingOrg(false);
    }
  }, []);

  useEffect(() => {
    if (activeOrg) {
      void loadOrganizationData(activeOrg.id);
    }
  }, [activeOrg, loadOrganizationData]);

  async function handleAddMember(e: FormEvent) {
    e.preventDefault();
    if (!activeOrg) return;
    setInviteMessage(null);
    setInviting(true);
    try {
      await api.addOrganizationMember(activeOrg.id, {
        email: inviteEmail,
        role: inviteRole,
      });
      setInviteEmail("");
      setInviteMessage({ type: "ok", text: "Member added to organization." });
      await loadOrganizationData(activeOrg.id);
    } catch (err) {
      setInviteMessage({
        type: "err",
        text: err instanceof ApiError ? err.message : "Failed to add member.",
      });
    } finally {
      setInviting(false);
    }
  }

  async function handleLogout() {
    await logout();
    router.push("/login");
  }

  if (loading || !user || !activeOrg) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading FleetPilot workspace...
      </div>
    );
  }

  const canManageMembers = activeOrg.role === "org_admin" || user.is_platform_super_admin;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <BrandMark href="/dashboard" />
            <div className="hidden sm:flex items-center gap-2">
              <Building2 className="h-4 w-4 text-slate-400" />
              <select
                aria-label="Select organization"
                value={activeOrg.id}
                onChange={(e) => setActiveOrgId(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm font-medium text-slate-800 focus:border-blue-600 focus:outline-none"
              >
                {organizations.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name} ({ROLE_LABELS[org.role]})
                  </option>
                ))}
              </select>
              <Link
                href="/onboarding"
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-3.5 w-3.5" />
                New org
              </Link>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden md:block text-right">
              <p className="text-sm font-medium text-slate-900">{user.full_name}</p>
              <p className="text-xs text-slate-500">{user.email}</p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              <LogOut className="h-4 w-4" />
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl w-full flex-1 px-4 sm:px-6 py-8 space-y-6">
        <div className="sm:hidden flex items-center gap-2">
          <select
            aria-label="Select organization"
            value={activeOrg.id}
            onChange={(e) => setActiveOrgId(e.target.value)}
            className="flex-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-sm font-medium text-slate-800"
          >
            {organizations.map((org) => (
              <option key={org.id} value={org.id}>
                {org.name}
              </option>
            ))}
          </select>
          <Link
            href="/onboarding"
            className="rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
          >
            + New
          </Link>
        </div>

        <section className="rounded-lg border border-slate-200 bg-white p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Active Organization
              </p>
              <h1 className="mt-1 text-2xl font-semibold text-slate-900">
                {orgDetail?.name || activeOrg.name}
              </h1>
              <p className="mt-1 text-sm text-slate-500 font-mono">
                slug: {orgDetail?.slug || activeOrg.slug}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="blue">{ROLE_LABELS[activeOrg.role]}</Badge>
              <Badge variant="green">{orgDetail?.status || activeOrg.status}</Badge>
            </div>
          </div>

          <div className="mt-6 grid gap-4 md:grid-cols-3 border-t border-slate-100 pt-5">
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
              <p className="mt-1 text-xs font-mono text-slate-700 break-all">{activeOrg.id}</p>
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
              {fetchingOrg ? "Refreshing..." : `${members.length} member(s)`}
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
      </main>
    </div>
  );
}
