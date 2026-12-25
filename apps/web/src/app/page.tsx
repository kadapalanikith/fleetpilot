import Link from "next/link";
import { ShieldCheck, Building2, Radio } from "lucide-react";

export default function HomePage() {
  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 font-semibold text-slate-900">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-blue-700 text-white text-sm font-bold">
              FP
            </span>
            <span className="tracking-tight text-lg">FleetPilot</span>
          </Link>
          <nav className="flex items-center gap-3">
            <Link
              href="/login"
              className="px-3.5 py-2 text-sm font-medium text-slate-700 hover:text-slate-900 rounded-md"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="px-3.5 py-2 text-sm font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-md transition-colors"
            >
              Get started
            </Link>
          </nav>
        </div>
      </header>

      <main className="flex-1 mx-auto max-w-6xl w-full px-4 sm:px-6 py-16">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            Fleet Operations Platform
          </p>
          <h1 className="mt-3 text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900">
            Multi-tenant fleet management built for operational control.
          </h1>
          <p className="mt-4 text-base text-slate-600 leading-relaxed">
            FleetPilot provides isolated organization workspaces, role-based access control, and a
            foundation engineered for real-time GPS tracking and fleet intelligence.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/register"
              className="px-5 py-2.5 text-sm font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-md transition-colors"
            >
              Create account
            </Link>
            <Link
              href="/login"
              className="px-5 py-2.5 text-sm font-medium text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 rounded-md transition-colors"
            >
              Sign in to workspace
            </Link>
          </div>
        </div>

        <div className="mt-14 grid gap-5 sm:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <Building2 className="h-5 w-5 text-blue-700" />
            <h2 className="mt-3 text-sm font-semibold text-slate-900">Tenant Isolation</h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Every organization operates in an isolated workspace with backend-enforced membership
              verification.
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <ShieldCheck className="h-5 w-5 text-blue-700" />
            <h2 className="mt-3 text-sm font-semibold text-slate-900">Role-Based Access</h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Centralized permissions for Organization Admins, Fleet Managers, and Drivers with full
              audit trails.
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <Radio className="h-5 w-5 text-blue-700" />
            <h2 className="mt-3 text-sm font-semibold text-slate-900">Telemetry Ready</h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Architected to integrate with an independent Traccar GPS engine in upcoming stages.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
