"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  ChevronDown,
  ClipboardList,
  CreditCard,
  Database,
  FileText,
  FileSearch,
  Gauge,
  LayoutDashboard,
  LogOut,
  Menu,
  RotateCw,
  Settings,
  SlidersHorizontal,
  TrendingUp,
  Users,
  Wrench,
  X,
  Zap,
} from "lucide-react";
import { ReactNode, useEffect, useState } from "react";
import { useAuth } from "@/components/auth/AuthProvider";
import { UserRole } from "@/services/auth";

const navigationByRole: Record<
  UserRole,
  Array<{ label: string; href: string; icon: typeof LayoutDashboard }>
> = {
  ADMIN: [
    { label: "Overview Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Consumption Analytics", href: "/consumption", icon: BarChart3 },
    { label: "Anomaly Monitoring", href: "/anomalies", icon: Activity },
    { label: "Consumer Segmentation", href: "/segmentation", icon: Users },
    { label: "Peak Demand Analysis", href: "/peak-demand", icon: Gauge },
    { label: "Consumption Forecasting", href: "/forecasting", icon: TrendingUp },
    { label: "Recommendations", href: "/recommendations", icon: SlidersHorizontal },
    { label: "Data Management", href: "/data-management", icon: Database },
    { label: "Meters", href: "/meters", icon: Zap },
    { label: "User Management", href: "/users", icon: Users },
    { label: "Audit log", href: "/audit", icon: FileSearch },
    { label: "Field operations", href: "/field/dashboard", icon: ClipboardList },
    { label: "Inspection tasks", href: "/field/tasks", icon: ClipboardList },
    { label: "Settings", href: "/settings", icon: Settings },
  ],
  ANALYST: [
    { label: "Overview Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Consumption Analytics", href: "/consumption", icon: BarChart3 },
    { label: "Anomaly Monitoring", href: "/anomalies", icon: Activity },
    { label: "Consumer Segmentation", href: "/segmentation", icon: Users },
    { label: "Peak Demand Analysis", href: "/peak-demand", icon: Gauge },
    { label: "Consumption Forecasting", href: "/forecasting", icon: TrendingUp },
    { label: "Recommendations", href: "/recommendations", icon: SlidersHorizontal },
    { label: "Data Management", href: "/data-management", icon: Database },
    { label: "Meters", href: "/meters", icon: Zap },
  ],
  OFFICER: [
    { label: "Utility Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Consumption Analytics", href: "/consumption", icon: BarChart3 },
    { label: "Peak Demand", href: "/peak-demand", icon: Gauge },
    { label: "Anomaly Reports", href: "/reports/anomalies", icon: Activity },
    { label: "Segmentation Reports", href: "/reports/segments", icon: Users },
    { label: "Forecasting Results", href: "/forecasting", icon: TrendingUp },
    { label: "Recommendations", href: "/recommendations", icon: SlidersHorizontal },
    { label: "Utility Reports", href: "/reports", icon: FileText },
  ],
  CONSUMER: [
    { label: "My Dashboard", href: "/consumer/dashboard", icon: LayoutDashboard },
    { label: "My Consumption", href: "/consumer/consumption", icon: BarChart3 },
    { label: "My Bills", href: "/consumer/bills", icon: CreditCard },
    { label: "My Meter", href: "/consumer/meters", icon: Zap },
    { label: "My Recommendations", href: "/consumer/recommendations", icon: SlidersHorizontal },
  ],
  FIELD_PERSON: [
    { label: "Field Dashboard", href: "/field/dashboard", icon: LayoutDashboard },
    { label: "Assigned Meters", href: "/field/meters", icon: Zap },
    { label: "Meter Events", href: "/field/events", icon: Activity },
    { label: "Power Failures", href: "/field/power-failures", icon: Wrench },
    { label: "Inspection Tasks", href: "/field/tasks", icon: ClipboardList },
    { label: "Field Activity Reports", href: "/field/reports", icon: FileText },
  ],
};

const homeByRole: Record<UserRole, string> = {
  ADMIN: "/dashboard",
  ANALYST: "/dashboard",
  OFFICER: "/dashboard",
  CONSUMER: "/consumer/dashboard",
  FIELD_PERSON: "/field/dashboard",
};

function titleFromPath(
  pathname: string,
  navigation: Array<{ label: string; href: string }>,
) {
  return navigation.find(
    (item) => item.href === pathname || pathname.startsWith(`${item.href}/`),
  )?.label ?? "Smart-meter Analysis";
}

function routeIsAllowed(
  pathname: string,
  navigation: Array<{ label: string; href: string }>,
) {
  return navigation.some(
    (item) => item.href === pathname || pathname.startsWith(`${item.href}/`),
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, status, refresh, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [logoutError, setLogoutError] = useState("");

  const navigation = user ? navigationByRole[user.role] : [];
  const home = user ? homeByRole[user.role] : "/dashboard";
  const allowed = routeIsAllowed(pathname, navigation);

  useEffect(() => {
    if (pathname === "/login") {
      if (status === "authenticated") router.replace(home);
      return;
    }
    if (status === "unauthenticated") {
      router.replace("/login");
    } else if (status === "authenticated" && (pathname === "/" || !allowed)) {
      router.replace(home);
    }
  }, [allowed, home, pathname, router, status]);

  if (pathname === "/login") return <>{children}</>;

  if (status === "loading" || status === "unauthenticated" || (status === "authenticated" && !allowed)) {
    return (
      <main className="grid min-h-screen place-items-center text-sm text-slate-600" role="status">
        Checking Smart-meter Analysis session...
      </main>
    );
  }

  if (status === "error") {
    return (
      <main className="grid min-h-screen place-items-center p-6">
        <section className="max-w-md rounded-xl border border-amber-200 bg-white p-6">
          <h1 className="font-bold text-slate-950">Unable to verify your session</h1>
          <p className="mt-2 text-sm text-slate-600">Check that the Smart-meter Analysis API is available, then try again.</p>
          <button type="button" onClick={() => void refresh()} className="mt-4 inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
            <RotateCw className="h-4 w-4" /> Retry
          </button>
        </section>
      </main>
    );
  }

  const initials = user?.full_name
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  async function handleLogout() {
    setLogoutError("");
    try {
      await logout();
      router.replace("/login");
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : "Unable to log out");
    }
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[256px_minmax(0,1fr)]">
      {open && (
        <button
          aria-label="Close navigation"
          className="fixed inset-0 z-40 bg-slate-950/40 lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={`fixed inset-y-0 left-0 z-50 w-[256px] bg-slate-950 text-white transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex h-[72px] items-center justify-between px-5">
          <Link href={home} className="flex items-center gap-3" onClick={() => setOpen(false)}>
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-teal-500">
              <Zap className="h-5 w-5" />
            </span>
            <div>
              <div className="whitespace-nowrap text-sm font-bold tracking-tight">Smart-meter Analysis</div>
              <div className="text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400">Energy Intelligence</div>
            </div>
          </Link>
          <button aria-label="Close menu" className="lg:hidden" onClick={() => setOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>
        <nav className="max-h-[calc(100vh-150px)] overflow-y-auto px-3 py-4">
          <div className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">Workspace</div>
          {navigation.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setOpen(false)}
                className={`mb-1 flex h-11 items-center gap-3 rounded-lg px-3 text-sm transition-colors ${active ? "bg-teal-500/15 text-teal-300" : "text-slate-300 hover:bg-slate-900 hover:text-white"}`}
              >
                <Icon className="h-[18px] w-[18px]" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
        <div className="absolute bottom-5 left-3 right-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
          <div className="text-xs text-slate-400">{user?.role.replaceAll("_", " ")}</div>
          <div className="mt-1 truncate text-sm font-semibold">{user?.full_name}</div>
        </div>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button aria-label="Open menu" className="grid h-10 w-10 place-items-center rounded-lg border border-slate-200 lg:hidden" onClick={() => setOpen(true)}>
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="hidden text-xs text-slate-500 sm:block">Workspace / <span className="text-slate-700">{titleFromPath(pathname, navigation)}</span></div>
              <h1 className="mt-0.5 text-lg font-bold text-slate-950 sm:text-xl">{titleFromPath(pathname, navigation)}</h1>
            </div>
          </div>
          <div className="flex items-center gap-2 sm:gap-3">
            <div className="relative">
              <button
                type="button"
                aria-label="Open profile menu"
                aria-expanded={profileOpen}
                onClick={() => setProfileOpen((current) => !current)}
                className="flex h-10 items-center gap-2 rounded-lg px-1 text-left"
              >
                <span className="grid h-9 w-9 place-items-center rounded-full bg-slate-900 text-xs font-bold text-white">{initials}</span>
                <span className="hidden xl:block">
                  <span className="block text-sm font-semibold text-slate-800">{user?.full_name}</span>
                  <span className="block text-xs text-slate-500">{user?.role}</span>
                </span>
                <ChevronDown className="hidden h-4 w-4 text-slate-400 xl:block" />
              </button>
              {profileOpen && (
                <div className="absolute right-0 top-12 z-50 w-64 rounded-xl border border-slate-200 bg-white p-3 shadow-lg">
                  <p className="truncate text-sm font-semibold text-slate-900">{user?.full_name}</p>
                  <p className="truncate text-xs text-slate-500">{user?.email}</p>
                  <p className="mt-1 text-xs font-medium text-teal-700">{user?.role}</p>
                  {logoutError && <p role="alert" className="mt-2 text-xs text-red-700">{logoutError}</p>}
                  <button type="button" onClick={() => void handleLogout()} className="mt-3 flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-sm font-medium text-slate-700 hover:bg-slate-50">
                    <LogOut className="h-4 w-4" /> Log out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        {children}
      </div>
    </div>
  );
}
