import type { LucideIcon } from "lucide-react";
import {
  CalendarDays,
  Facebook,
  FileImage,
  History,
  Logs,
  Plus,
  Settings,
  Sparkles,
} from "lucide-react";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";

type SectionConfig = {
  icon: LucideIcon;
  description: string;
  action: string;
  rows: { primary: string; secondary: string; status: string }[];
};

const sections: Record<string, SectionConfig> = {
  pages: {
    icon: Facebook,
    description: "Manage Facebook Pages connected through the official Meta Graph API.",
    action: "Connect page",
    rows: [
      { primary: "Nordic Living", secondary: "Home decor · 42.8K followers", status: "Active" },
      { primary: "Studio North", secondary: "Creative studio · 18.2K followers", status: "Active" },
      { primary: "Oslo Daily", secondary: "Local media · 67.1K followers", status: "Review" },
    ],
  },
  media: {
    icon: FileImage,
    description: "Organize photos and videos before adding them to your publishing queue.",
    action: "Add media",
    rows: [
      { primary: "Summer Campaign", secondary: "48 assets · Updated today", status: "Ready" },
      { primary: "Behind the Scenes", secondary: "22 assets · Updated yesterday", status: "Ready" },
      { primary: "Product Library", secondary: "178 assets · Updated Jun 10", status: "Syncing" },
    ],
  },
  captions: {
    icon: Sparkles,
    description: "Create, refine, and save on-brand caption drafts for upcoming posts.",
    action: "New caption",
    rows: [
      { primary: "Summer launch announcement", secondary: "Warm and confident · 142 words", status: "Draft" },
      { primary: "Friday community prompt", secondary: "Conversational · 64 words", status: "Approved" },
      { primary: "Studio tour", secondary: "Playful · 91 words", status: "Draft" },
    ],
  },
  schedule: {
    icon: CalendarDays,
    description: "Plan Page posts with a clear calendar and review queue.",
    action: "Schedule post",
    rows: [
      { primary: "Summer collection launch", secondary: "Today at 09:30 · Nordic Living", status: "Scheduled" },
      { primary: "Behind the scenes reel", secondary: "Today at 14:00 · Studio North", status: "Scheduled" },
      { primary: "Weekend inspiration", secondary: "Tomorrow at 10:15 · Oslo Daily", status: "Draft" },
    ],
  },
  history: {
    icon: History,
    description: "Review successful, pending, and failed publishing activity.",
    action: "Export history",
    rows: [
      { primary: "Monday moodboard", secondary: "Jun 13 at 18:30 · Nordic Living", status: "Published" },
      { primary: "Team spotlight", secondary: "Jun 12 at 12:00 · Studio North", status: "Published" },
      { primary: "City guide carousel", secondary: "Jun 11 at 17:45 · Oslo Daily", status: "Published" },
    ],
  },
  settings: {
    icon: Settings,
    description: "Configure workspace defaults, timezone, and publishing preferences.",
    action: "Save settings",
    rows: [
      { primary: "Workspace timezone", secondary: "Europe/Oslo", status: "Configured" },
      { primary: "Default approval flow", secondary: "Review required before scheduling", status: "Enabled" },
      { primary: "Meta Graph API", secondary: "Connection begins in Phase 2", status: "Pending" },
    ],
  },
  logs: {
    icon: Logs,
    description: "Inspect local API and automation events for this workspace.",
    action: "Refresh logs",
    rows: [
      { primary: "Health check completed", secondary: "Backend · Just now · 200 OK", status: "Success" },
      { primary: "Database initialized", secondary: "SQLite · Local environment", status: "Success" },
      { primary: "Frontend session started", secondary: "Vite · Development", status: "Info" },
    ],
  },
};

export function SectionPage({ section }: { section: keyof typeof sections }) {
  const config = sections[section];
  const Icon = config.icon;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <p className="max-w-2xl text-sm leading-6 text-slate-500">{config.description}</p>
        <Button>
          <Plus className="size-4" />
          {config.action}
        </Button>
      </div>
      <Card>
        <div className="flex items-center gap-3 border-b border-slate-100 p-5">
          <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
            <Icon className="size-5" />
          </div>
          <div>
            <h2 className="font-bold">Phase 1 workspace</h2>
            <p className="text-sm text-slate-500">Mock data for layout and flow validation</p>
          </div>
        </div>
        <div className="divide-y divide-slate-100">
          {config.rows.map((row) => (
            <div
              className="flex flex-col justify-between gap-3 px-5 py-4 sm:flex-row sm:items-center"
              key={row.primary}
            >
              <div>
                <p className="text-sm font-semibold">{row.primary}</p>
                <p className="mt-1 text-xs text-slate-500">{row.secondary}</p>
              </div>
              <Badge
                tone={
                  ["Active", "Ready", "Approved", "Scheduled", "Published", "Configured", "Enabled", "Success"].includes(
                    row.status,
                  )
                    ? "green"
                    : row.status === "Review" || row.status === "Pending"
                      ? "amber"
                      : "slate"
                }
              >
                {row.status}
              </Badge>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
