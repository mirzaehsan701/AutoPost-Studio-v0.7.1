import {
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Clock3,
  FileImage,
  Plus,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useEffect, useState } from "react";

import { ApiHealthCard } from "../components/api-health-card";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { apiRequest } from "../lib/api";

type MediaStats = {
  queue_count: number;
  new_media_detected_count: number;
};

const queue = [
  { time: "09:30", day: "Today", title: "Summer collection launch", page: "Nordic Living", type: "Photo" },
  { time: "14:00", day: "Today", title: "Behind the scenes reel", page: "Studio North", type: "Reel" },
  { time: "10:15", day: "Tomorrow", title: "Weekend inspiration", page: "Oslo Daily", type: "Carousel" },
];

export function DashboardPage() {
  const [mediaStats, setMediaStats] = useState<MediaStats>({
    queue_count: 0,
    new_media_detected_count: 0,
  });

  useEffect(() => {
    apiRequest<MediaStats>("/media/stats")
      .then(setMediaStats)
      .catch(() => undefined);
  }, []);

  const stats = [
    { label: "Connected pages", value: "3", note: "Official Page connections", icon: CheckCircle2 },
    {
      label: "Media queue",
      value: String(mediaStats.queue_count),
      note: "Awaiting workflow completion",
      icon: FileImage,
    },
    {
      label: "New media detected",
      value: String(mediaStats.new_media_detected_count),
      note: "Added in the last 24 hours",
      icon: TrendingUp,
    },
    { label: "Scheduled", value: "18", note: "Phase 1 mock schedule", icon: CalendarClock },
  ];

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="max-w-2xl text-sm leading-6 text-slate-500">
            Plan and monitor your Facebook Page content from one focused workspace.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary">
            <Sparkles className="size-4" />
            Draft caption
          </Button>
          <Button>
            <Plus className="size-4" />
            New post
          </Button>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map(({ label, value, note, icon: Icon }) => (
          <Card className="p-5" key={label}>
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-slate-500">{label}</p>
              <Icon className="size-5 text-brand-600" />
            </div>
            <p className="mt-5 text-3xl font-bold tracking-tight">{value}</p>
            <p className="mt-1 text-xs text-slate-500">{note}</p>
          </Card>
        ))}
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.55fr_1fr]">
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 p-5">
            <div>
              <h2 className="font-bold">Upcoming queue</h2>
              <p className="mt-1 text-sm text-slate-500">Your next scheduled posts</p>
            </div>
            <Button variant="ghost">
              View schedule
              <ArrowRight className="size-4" />
            </Button>
          </div>
          <div className="divide-y divide-slate-100">
            {queue.map((item) => (
              <div
                className="grid grid-cols-[68px_1fr_auto] items-center gap-4 px-5 py-4"
                key={item.title}
              >
                <div>
                  <p className="text-sm font-bold">{item.time}</p>
                  <p className="text-xs text-slate-400">{item.day}</p>
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold">{item.title}</p>
                  <p className="mt-1 text-xs text-slate-500">{item.page}</p>
                </div>
                <Badge>{item.type}</Badge>
              </div>
            ))}
          </div>
        </Card>

        <div className="space-y-6">
          <ApiHealthCard />
          <Card className="bg-ink p-5 text-white">
            <div className="flex items-center gap-3">
              <div className="grid size-10 place-items-center rounded-xl bg-white/10">
                <Clock3 className="size-5 text-emerald-300" />
              </div>
              <div>
                <p className="font-semibold">Best posting window</p>
                <p className="text-xs text-slate-300">Based on mock Phase 1 data</p>
              </div>
            </div>
            <p className="mt-5 text-3xl font-bold">18:00 - 20:00</p>
            <p className="mt-2 text-sm leading-6 text-slate-300">
              Evening posts show the strongest projected engagement across connected pages.
            </p>
          </Card>
        </div>
      </section>
    </div>
  );
}
