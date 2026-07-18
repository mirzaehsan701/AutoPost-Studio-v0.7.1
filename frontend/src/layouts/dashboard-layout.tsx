import { useState } from "react";
import { Bell, Menu, Search } from "lucide-react";
import { Outlet, useLocation } from "react-router-dom";

import { Sidebar } from "../components/sidebar";

const titles: Record<string, { title: string; eyebrow: string }> = {
  "/": { title: "Good morning, Ehsan", eyebrow: "Command center" },
  "/pages": { title: "Facebook Pages", eyebrow: "Connections" },
  "/media": { title: "Media Folders", eyebrow: "Content library" },
  "/captions": { title: "AI Captions", eyebrow: "Creative workspace" },
  "/schedule": { title: "Smart Schedule", eyebrow: "Publishing planner" },
  "/history": { title: "Post History", eyebrow: "Publishing activity" },
  "/settings": { title: "Settings", eyebrow: "Workspace preferences" },
  "/logs": { title: "Logs", eyebrow: "System activity" },
};

export function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();
  const heading = titles[location.pathname] ?? titles["/"];

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="lg:pl-72">
        <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-canvas/90 backdrop-blur">
          <div className="flex h-20 items-center gap-4 px-4 sm:px-7 lg:px-10">
            <button
              aria-label="Open navigation"
              className="rounded-xl border border-slate-200 bg-white p-2 text-slate-600 lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="size-5" />
            </button>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-600">
                {heading.eyebrow}
              </p>
              <h1 className="truncate text-xl font-bold tracking-tight sm:text-2xl">
                {heading.title}
              </h1>
            </div>
            <label className="hidden h-10 w-56 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 md:flex">
              <Search className="size-4 text-slate-400" />
              <input
                aria-label="Search workspace"
                className="w-full bg-transparent text-sm outline-none placeholder:text-slate-400"
                placeholder="Search workspace"
              />
            </label>
            <button className="relative rounded-xl border border-slate-200 bg-white p-2.5 text-slate-600">
              <Bell className="size-5" />
              <span className="absolute right-2 top-2 size-1.5 rounded-full bg-brand-500" />
            </button>
            <div className="grid size-10 place-items-center rounded-xl bg-amber-100 text-sm font-bold text-amber-800">
              EH
            </div>
          </div>
        </header>
        <main className="px-4 py-6 sm:px-7 lg:px-10 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
