import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  CalendarClock,
  CheckCircle2,
  CloudUpload,
  PlayCircle,
  Plus,
  Rocket,
  Trash2,
} from "lucide-react";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { apiRequest } from "../lib/api";

type AutopilotSettings = {
  enabled: boolean;
  posting_times: string[];
  default_page_id: string;
  auto_caption: boolean;
  loop_running: boolean;
};

type RunResult = {
  scanned_added: number;
  captions_generated: number;
  planned: number;
  pushed: number;
  failed: number;
  skipped: number;
  errors: string[];
};

type ScheduleItem = {
  id: number;
  media_id: number | null;
  filename: string;
  media_type: string;
  page_name: string;
  scheduled_for: string;
  status: "planned" | "pushed" | "failed";
  notes: string | null;
};

type ConnectedPage = {
  page_id: string;
  page_name: string;
  connection_status: string;
  posting_enabled: boolean;
};

type PagesResponse = { connected_pages: ConnectedPage[] };

type PageAutopilot = {
  page_id: string;
  page_name: string;
  posting_enabled: boolean;
  content_folder: string;
  posting_times: string;
  caption_language: string;
  caption_tone: string;
};

type PageInsights = {
  page_id: string;
  page_name: string;
  followers: number;
  impressions_28d: number;
  engagements_28d: number;
  video_views_28d: number;
  error: string | null;
};

function statusTone(status: ScheduleItem["status"]) {
  if (status === "pushed") return "green";
  if (status === "failed") return "red";
  return "amber";
}

function statusLabel(status: ScheduleItem["status"]) {
  if (status === "pushed") return "on Facebook";
  if (status === "failed") return "failed";
  return "waiting to push";
}

export function SchedulePage() {
  const [settings, setSettings] = useState<AutopilotSettings | null>(null);
  const [enabled, setEnabled] = useState(false);
  const [autoCaption, setAutoCaption] = useState(true);
  const [times, setTimes] = useState<string[]>(["10:00", "14:00", "18:00"]);
  const [newTime, setNewTime] = useState("");
  const [defaultPage, setDefaultPage] = useState("");
  const [pages, setPages] = useState<ConnectedPage[]>([]);
  const [upcoming, setUpcoming] = useState<ScheduleItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastRun, setLastRun] = useState<RunResult | null>(null);
  const [pageSettings, setPageSettings] = useState<PageAutopilot[]>([]);
  const [insights, setInsights] = useState<Record<string, PageInsights>>({});
  const [savingPage, setSavingPage] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [settingsData, upcomingData, pagesData, pageAutopilot] = await Promise.all([
        apiRequest<AutopilotSettings>("/schedule/settings"),
        apiRequest<ScheduleItem[]>("/schedule/upcoming"),
        apiRequest<PagesResponse>("/facebook/pages"),
        apiRequest<PageAutopilot[]>("/facebook/pages/autopilot"),
      ]);
      setPageSettings(pageAutopilot);
      apiRequest<PageInsights[]>("/facebook/insights")
        .then((rows) =>
          setInsights(Object.fromEntries(rows.map((row) => [row.page_id, row]))),
        )
        .catch(() => undefined);
      setSettings(settingsData);
      setEnabled(settingsData.enabled);
      setAutoCaption(settingsData.auto_caption);
      setTimes(settingsData.posting_times);
      setDefaultPage(settingsData.default_page_id);
      setUpcoming(upcomingData);
      setPages(
        pagesData.connected_pages.filter(
          (page) => page.connection_status === "active",
        ),
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load schedule.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const addTime = () => {
    const value = newTime.trim();
    if (!/^\d{1,2}:\d{2}$/.test(value)) {
      setError("Time must look like HH:MM, e.g. 09:30");
      return;
    }
    setError(null);
    if (!times.includes(value)) setTimes([...times, value].sort());
    setNewTime("");
  };

  const removeTime = (value: string) => {
    setTimes(times.filter((time) => time !== value));
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiRequest<AutopilotSettings>("/schedule/settings", {
        method: "PUT",
        body: JSON.stringify({
          enabled,
          posting_times: times,
          default_page_id: defaultPage,
          auto_caption: autoCaption,
        }),
      });
      setSettings(updated);
      setMessage(
        updated.enabled
          ? "AutoPilot is ON. New media will be captioned, scheduled, and pushed to Facebook automatically."
          : "AutoPilot settings saved. AutoPilot is currently off.",
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save settings.");
    } finally {
      setSaving(false);
    }
  };

  const runNow = async () => {
    setRunning(true);
    setError(null);
    setMessage(null);
    setLastRun(null);
    try {
      const result = await apiRequest<RunResult>("/schedule/run", { method: "POST" });
      setLastRun(result);
      setMessage(
        `Cycle complete: ${result.scanned_added} new files, ${result.captions_generated} captions, ` +
          `${result.planned} planned, ${result.pushed} pushed to Facebook, ${result.failed} failed.`,
      );
      await load();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "AutoPilot run failed.");
    } finally {
      setRunning(false);
    }
  };

  const updatePageField = (
    pageId: string,
    field: keyof PageAutopilot,
    value: string,
  ) => {
    setPageSettings((rows) =>
      rows.map((row) =>
        row.page_id === pageId ? { ...row, [field]: value } : row,
      ),
    );
  };

  const savePage = async (row: PageAutopilot) => {
    setSavingPage(row.page_id);
    setError(null);
    try {
      await apiRequest<PageAutopilot>(`/facebook/pages/${row.page_id}/autopilot`, {
        method: "PUT",
        body: JSON.stringify({
          content_folder: row.content_folder,
          posting_times: row.posting_times,
          caption_language: row.caption_language,
          caption_tone: row.caption_tone,
        }),
      });
      setMessage(`${row.page_name} settings saved.`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save page settings.");
    } finally {
      setSavingPage(null);
    }
  };

  return (
    <div className="space-y-6">
      <p className="max-w-2xl text-sm leading-6 text-slate-500">
        AutoPilot scans your folders, writes captions, and schedules every post
        on Facebook's own servers. Once posts are pushed, they publish on time
        even if this computer is switched off.
      </p>

      <div className="grid gap-6 xl:grid-cols-[420px,1fr]">
        <Card>
          <div className="flex items-center gap-3 border-b border-slate-100 p-5">
            <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
              <Rocket className="size-5" />
            </div>
            <div>
              <h2 className="font-bold">AutoPilot</h2>
              <p className="text-sm text-slate-500">
                {settings?.loop_running ? "Background loop active" : "Background loop idle"}
              </p>
            </div>
          </div>

          <form className="space-y-5 p-5" onSubmit={save}>
            <label className="flex items-center justify-between gap-3">
              <span className="text-sm font-semibold text-slate-700">
                AutoPilot enabled
              </span>
              <input
                checked={enabled}
                className="size-5 accent-brand-600"
                onChange={(event) => setEnabled(event.target.checked)}
                type="checkbox"
              />
            </label>

            <label className="flex items-center justify-between gap-3">
              <span className="text-sm font-semibold text-slate-700">
                Auto-generate captions
              </span>
              <input
                checked={autoCaption}
                className="size-5 accent-brand-600"
                onChange={(event) => setAutoCaption(event.target.checked)}
                type="checkbox"
              />
            </label>

            <div>
              <span className="text-sm font-semibold text-slate-700">Default Facebook Page</span>
              <select
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                onChange={(event) => setDefaultPage(event.target.value)}
                value={defaultPage}
              >
                <option value="">First active page</option>
                {pages.map((page) => (
                  <option key={page.page_id} value={page.page_id}>
                    {page.page_name}
                    {page.posting_enabled ? "" : " (posting disabled)"}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="text-sm font-semibold text-slate-700">Daily posting times</span>
              <div className="mt-2 flex flex-wrap gap-2">
                {times.map((time) => (
                  <span
                    className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-sm font-medium text-slate-700"
                    key={time}
                  >
                    {time}
                    <button
                      aria-label={`Remove ${time}`}
                      className="text-slate-400 hover:text-red-600"
                      onClick={() => removeTime(time)}
                      type="button"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </span>
                ))}
              </div>
              <div className="mt-2 flex gap-2">
                <input
                  className="h-10 w-28 rounded-xl border border-slate-200 bg-white px-3 text-sm"
                  onChange={(event) => setNewTime(event.target.value)}
                  placeholder="09:30"
                  value={newTime}
                />
                <Button onClick={addTime} type="button" variant="secondary">
                  <Plus className="size-4" /> Add time
                </Button>
              </div>
              <p className="mt-2 text-xs text-slate-500">
                Example: 3 times a day fits 50 photos into about 17 days.
              </p>
            </div>

            {error && <p className="text-sm font-medium text-red-600">{error}</p>}
            {message && (
              <p className="flex items-start gap-2 text-sm font-medium text-emerald-700">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0" />
                {message}
              </p>
            )}

            <div className="flex gap-3">
              <Button disabled={saving} type="submit">
                {saving ? "Saving..." : "Save AutoPilot settings"}
              </Button>
              <Button disabled={running} onClick={runNow} type="button" variant="secondary">
                <PlayCircle className="size-4" />
                {running ? "Running..." : "Run now"}
              </Button>
            </div>
          </form>
        </Card>

        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 p-5">
            <div className="flex items-center gap-3">
              <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
                <CalendarClock className="size-5" />
              </div>
              <div>
                <h2 className="font-bold">Upcoming schedule</h2>
                <p className="text-sm text-slate-500">
                  {upcoming.filter((item) => item.status === "pushed").length} already on
                  Facebook's servers
                </p>
              </div>
            </div>
            <Badge tone="green">
              <CloudUpload className="mr-1 inline size-3.5" />
              Server-side publishing
            </Badge>
          </div>

          <div className="max-h-[560px] overflow-y-auto">
            {upcoming.length === 0 && (
              <p className="p-5 text-sm text-slate-500">
                Nothing scheduled yet. Add media to your folders and run AutoPilot.
              </p>
            )}
            {upcoming.map((item) => (
              <div
                className="flex items-center justify-between gap-3 border-b border-slate-50 px-5 py-3.5"
                key={item.id}
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-800">
                    {item.filename}
                  </p>
                  <p className="text-xs text-slate-500">
                    {item.page_name} · {item.media_type}
                    {item.notes ? ` · ${item.notes}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  <span className="text-sm font-medium text-slate-700">
                    {new Date(item.scheduled_for).toLocaleString([], {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                  <Badge tone={statusTone(item.status)}>{statusLabel(item.status)}</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card>
        <div className="border-b border-slate-100 p-5">
          <h2 className="font-bold">Per-page setup</h2>
          <p className="mt-1 text-sm text-slate-500">
            Give every Page its own content folder, posting times, and caption
            language. Files dropped in a Page's folder are posted only to that
            Page — never duplicated across Pages.
          </p>
        </div>
        {pageSettings.length === 0 && (
          <p className="p-5 text-sm text-slate-500">
            Connect a Facebook Page first, then configure it here.
          </p>
        )}
        <div className="divide-y divide-slate-50">
          {pageSettings.map((row) => {
            const stats = insights[row.page_id];
            return (
              <div className="space-y-3 p-5" key={row.page_id}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold text-slate-800">{row.page_name}</p>
                  <div className="flex flex-wrap gap-2 text-xs text-slate-500">
                    {stats && !stats.error ? (
                      <>
                        <span className="rounded-lg bg-slate-100 px-2 py-1">
                          {stats.followers.toLocaleString()} followers
                        </span>
                        <span className="rounded-lg bg-slate-100 px-2 py-1">
                          {stats.impressions_28d.toLocaleString()} reach / 28d
                        </span>
                        <span className="rounded-lg bg-slate-100 px-2 py-1">
                          {stats.video_views_28d.toLocaleString()} video views / 28d
                        </span>
                      </>
                    ) : (
                      <span className="rounded-lg bg-slate-100 px-2 py-1">
                        Insights unavailable
                      </span>
                    )}
                  </div>
                </div>
                <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                  <label className="block">
                    <span className="text-xs font-semibold text-slate-600">Content folder</span>
                    <input
                      className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                      onChange={(event) =>
                        updatePageField(row.page_id, "content_folder", event.target.value)
                      }
                      placeholder="C:\content\this-page"
                      value={row.content_folder}
                    />
                  </label>
                  <label className="block">
                    <span className="text-xs font-semibold text-slate-600">Posting times</span>
                    <input
                      className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                      onChange={(event) =>
                        updatePageField(row.page_id, "posting_times", event.target.value)
                      }
                      placeholder="10:00,14:00,18:00"
                      value={row.posting_times}
                    />
                  </label>
                  <label className="block">
                    <span className="text-xs font-semibold text-slate-600">Caption language</span>
                    <select
                      className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                      onChange={(event) =>
                        updatePageField(row.page_id, "caption_language", event.target.value)
                      }
                      value={row.caption_language}
                    >
                      <option value="">App default</option>
                      <option value="English">English</option>
                      <option value="Roman Urdu">Roman Urdu</option>
                      <option value="Urdu">Urdu</option>
                      <option value="Norwegian">Norwegian</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-xs font-semibold text-slate-600">Caption tone</span>
                    <select
                      className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                      onChange={(event) =>
                        updatePageField(row.page_id, "caption_tone", event.target.value)
                      }
                      value={row.caption_tone}
                    >
                      <option value="">App default</option>
                      <option value="Viral">Viral</option>
                      <option value="Professional">Professional</option>
                      <option value="Emotional">Emotional</option>
                      <option value="Funny">Funny</option>
                      <option value="Product promotion">Product promotion</option>
                      <option value="Storytelling">Storytelling</option>
                      <option value="News style">News style</option>
                    </select>
                  </label>
                </div>
                <Button
                  disabled={savingPage === row.page_id}
                  onClick={() => savePage(row)}
                  type="button"
                  variant="secondary"
                >
                  {savingPage === row.page_id ? "Saving..." : `Save ${row.page_name}`}
                </Button>
              </div>
            );
          })}
        </div>
      </Card>

      {lastRun && lastRun.errors.length > 0 && (
        <Card className="border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-semibold text-amber-800">Run warnings:</p>
          <ul className="mt-1 space-y-0.5 text-sm text-amber-800">
            {lastRun.errors.map((item, index) => (
              <li key={index}>• {item}</li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
