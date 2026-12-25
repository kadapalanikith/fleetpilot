"use client";

import { useEffect, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  Building2,
  Cpu,
  LayoutDashboard,
  LogOut,
  MapPin,
  Plus,
  Route,
  Shield,
  Truck,
  Users,
} from "lucide-react";
import { ROLE_LABELS } from "@fleetpilot/shared";
import { useAuth } from "@/components/AuthProvider";
import { BrandMark } from "@/components/ui/BrandMark";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/tracking", label: "Live Map", icon: MapPin },
  { href: "/fleet/vehicles", label: "Vehicles", icon: Truck },
  { href: "/fleet/drivers", label: "Drivers", icon: Users },
  { href: "/fleet/devices", label: "GPS Devices", icon: Cpu },
  { href: "/trips", label: "Trips", icon: Route },
  { href: "/geofences", label: "Geofences", icon: Shield },
  { href: "/alerts", label: "Alerts", icon: Bell },
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, organizations, activeOrg, loading, setActiveOrgId, logout } = useAuth();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    } else if (!loading && user && organizations.length === 0) {
      router.replace("/onboarding");
    }
  }, [loading, user, organizations.length, router]);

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

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white sticky top-0 z-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-5">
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

        <nav className="border-t border-slate-100 bg-white overflow-x-auto">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 flex items-center gap-1 py-1.5">
            {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
              const active = pathname === href || pathname.startsWith(`${href}/`);
              return (
                <Link
                  key={href}
                  href={href}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium whitespace-nowrap transition-colors ${
                    active
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </Link>
              );
            })}
          </div>
        </nav>
      </header>

      <main className="mx-auto max-w-7xl w-full flex-1 px-4 sm:px-6 py-6">{children}</main>
    </div>
  );
}
