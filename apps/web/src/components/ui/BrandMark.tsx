import Link from "next/link";

export function BrandMark({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2.5 font-semibold text-slate-900">
      <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-blue-700 text-white text-xs font-bold tracking-wide">
        FP
      </span>
      <span className="tracking-tight text-base">FleetPilot</span>
    </Link>
  );
}
