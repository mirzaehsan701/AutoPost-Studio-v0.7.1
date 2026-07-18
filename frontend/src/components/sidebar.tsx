import {
  CalendarClock,
  Files,
  History,
  LayoutDashboard,
  Logs,
  PanelLeftClose,
  Settings,
  Sparkles,
  X,
  type LucideIcon,
} from "lucide-react";
import { NavLink } from "react-router-dom";

import { cn } from "../lib/utils";

type SidebarProps = {
  open: boolean;
  onClose: () => void;
};

type NavItem = {
  label: string;
  path: string;
  icon: LucideIcon;
};

const navItems: NavItem[] = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard },
  { label: "Facebook Pages", path: "/pages", icon: PanelLeftClose },
  { label: "Media Folders", path: "/media", icon: Files },
  { label: "AI Captions", path: "/captions", icon: Sparkles },
  { label: "Smart Schedule", path: "/schedule", icon: CalendarClock },
  { label: "Post History", path: "/history", icon: History },
  { label: "Settings", path: "/settings", icon: Settings },
  { label: "Logs", path: "/logs", icon: Logs },
];

export function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      {open && (
        <button
          aria-label="Close navigation"
          className="fixed inset-0 z-30 bg-slate-950/30 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-slate-200 bg-white px-4 py-5 transition-transform duration-200 lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex items-center justify-between px-2">
          <div className="flex items-center gap-3">
            <div className="grid size-10 place-items-center rounded-2xl bg-ink text-sm font-black text-white">
              AP
            </div>
            <div>
              <p className="font-bold tracking-tight text-ink">AutoPost</p>
              <p className="text-xs text-slate-500">Social studio</p>
            </div>
          </div>
          <button
            aria-label="Close sidebar"
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
            onClick={onClose}
          >
            <X className="size-5" />
          </button>
        </div>

        <nav className="mt-9 space-y-1">
          {navItems.map(({ label, path, icon: Icon }) => (
            <NavLink
              end={path === "/"}
              key={path}
              onClick={onClose}
              to={path}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
                  isActive
                    ? "bg-brand-50 text-brand-700"
                    : "text-slate-600 hover:bg-slate-50 hover:text-ink",
                )
              }
            >
              <Icon className="size-[18px]" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto rounded-2xl bg-ink p-4 text-white">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-emerald-300">
            Phase 4
          </p>
          <p className="mt-2 text-sm font-semibold">AI caption studio</p>
          <p className="mt-1 text-xs leading-5 text-slate-300">
            Generate and edit Facebook Page captions with Gemini or local fallback.
          </p>
        </div>
      </aside>
    </>
  );
}
