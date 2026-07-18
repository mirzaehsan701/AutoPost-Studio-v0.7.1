import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  FileImage,
  FolderOpen,
  Loader2,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
  Video,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { apiRequest } from "../lib/api";

type FolderSettings = {
  image_folder_path: string;
  video_folder_path: string;
  posted_folder_path: string;
  failed_folder_path: string;
  watcher_running: boolean;
};

type AssignedPage = {
  page_id: string;
  page_name: string;
};

type MediaItem = {
  id: number;
  filename: string;
  original_path: string;
  media_type: "image" | "video";
  mime_type: string;
  file_hash: string;
  size: number;
  status: "queued" | "caption_pending" | "ready" | "scheduled" | "posted" | "failed" | "missing";
  caption_status: string;
  assigned_page: AssignedPage | null;
  created_at: string;
};

type FacebookPagesResponse = {
  connected_pages: Array<{
    page_id: string;
    page_name: string;
    connection_status: string;
  }>;
};

type ScanResult = {
  scanned: number;
  added: number;
  duplicates: number;
  unsupported: number;
  removed: number;
  errors: string[];
};

const emptySettings: FolderSettings = {
  image_folder_path: "",
  video_folder_path: "",
  posted_folder_path: "",
  failed_folder_path: "",
  watcher_running: false,
};

const folderFields = [
  ["image_folder_path", "Image folder", "JPG, JPEG, PNG, WEBP"],
  ["video_folder_path", "Video folder", "MP4, MOV"],
  ["posted_folder_path", "Posted folder", "Reserved for successfully posted media"],
  ["failed_folder_path", "Failed folder", "Reserved for failed media"],
] as const;

const statuses: MediaItem["status"][] = [
  "queued",
  "caption_pending",
  "ready",
  "scheduled",
  "posted",
  "failed",
  "missing",
];

function statusTone(status: MediaItem["status"]) {
  if (status === "ready" || status === "posted") return "green";
  if (status === "caption_pending" || status === "scheduled") return "amber";
  if (status === "failed" || status === "missing") return "red";
  return "slate";
}

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function MediaFoldersPage() {
  const navigate = useNavigate();
  const [settings, setSettings] = useState<FolderSettings>(emptySettings);
  const [queue, setQueue] = useState<MediaItem[]>([]);
  const [pages, setPages] = useState<AssignedPage[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [folderData, queueData, pageData] = await Promise.all([
        apiRequest<FolderSettings>("/media/settings"),
        apiRequest<MediaItem[]>("/media/queue"),
        apiRequest<FacebookPagesResponse>("/facebook/pages"),
      ]);
      setSettings(folderData);
      setQueue(queueData);
      setPages(
        pageData.connected_pages
          .filter((page) => page.connection_status === "active")
          .map((page) => ({ page_id: page.page_id, page_name: page.page_name })),
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load media queue.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const saveSettings = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const saved = await apiRequest<FolderSettings>("/media/settings", {
        method: "PUT",
        body: JSON.stringify({
          image_folder_path: settings.image_folder_path,
          video_folder_path: settings.video_folder_path,
          posted_folder_path: settings.posted_folder_path,
          failed_folder_path: settings.failed_folder_path,
        }),
      });
      setSettings(saved);
      setMessage(
        saved.watcher_running
          ? "Folder settings saved. Automatic monitoring is active."
          : "Folder settings saved.",
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save folders.");
    } finally {
      setSaving(false);
    }
  };

  const scanNow = async () => {
    setScanning(true);
    setMessage(null);
    setError(null);
    try {
      const result = await apiRequest<ScanResult>("/media/scan", { method: "POST" });
      setMessage(
        `Scan complete: ${result.added} added, ${result.duplicates} duplicates ignored, ${result.unsupported} unsupported, ${result.removed} missing files flagged.`,
      );
      await loadData();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Folder scan failed.");
    } finally {
      setScanning(false);
    }
  };

  const updateItem = async (
    item: MediaItem,
    update: { status?: MediaItem["status"]; assigned_page_id?: string | null },
  ) => {
    try {
      const updated = await apiRequest<MediaItem>(`/media/${item.id}`, {
        method: "PATCH",
        body: JSON.stringify(update),
      });
      setQueue((current) =>
        current.map((entry) => (entry.id === updated.id ? updated : entry)),
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to update media.");
    }
  };

  const removeItem = async (item: MediaItem) => {
    try {
      await apiRequest<void>(`/media/${item.id}`, { method: "DELETE" });
      setQueue((current) => current.filter((entry) => entry.id !== item.id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to remove media.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="max-w-2xl text-sm leading-6 text-slate-500">
            Monitor local image and video folders. Supported files are hashed and added once.
          </p>
          <div className="mt-2 flex items-center gap-2">
            <span
              className={`size-2 rounded-full ${
                settings.watcher_running ? "bg-emerald-500" : "bg-slate-300"
              }`}
            />
            <span className="text-xs font-medium text-slate-500">
              Watchdog {settings.watcher_running ? "monitoring active" : "not active"}
            </span>
          </div>
        </div>
        <Button disabled={scanning} onClick={() => void scanNow()}>
          {scanning ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            <RefreshCw className="size-4" />
          )}
          Scan Now
        </Button>
      </div>

      <Card>
        <div className="flex items-center gap-3 border-b border-slate-100 p-5">
          <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
            <FolderOpen className="size-5" />
          </div>
          <div>
            <h2 className="font-bold">Local media folders</h2>
            <p className="text-sm text-slate-500">All four folders must already exist.</p>
          </div>
        </div>
        <form className="grid gap-5 p-5 lg:grid-cols-2" onSubmit={saveSettings}>
          {folderFields.map(([key, label, hint]) => (
            <label className="block" key={key}>
              <span className="text-sm font-semibold text-slate-700">{label}</span>
              <input
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 px-3 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
                onChange={(event) =>
                  setSettings((current) => ({ ...current, [key]: event.target.value }))
                }
                placeholder={`D:\\AutoPost Media\\${label}`}
                required
                value={settings[key]}
              />
              <p className="mt-1.5 text-xs text-slate-500">{hint}</p>
            </label>
          ))}
          <div className="lg:col-span-2">
            {error && <p className="mb-3 text-sm font-medium text-red-600">{error}</p>}
            {message && (
              <p className="mb-3 flex items-center gap-2 text-sm font-medium text-emerald-700">
                <CheckCircle2 className="size-4" />
                {message}
              </p>
            )}
            <Button disabled={saving}>
              <Save className="size-4" />
              {saving ? "Saving..." : "Save folder settings"}
            </Button>
          </div>
        </form>
      </Card>

      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 p-5">
          <div>
            <h2 className="font-bold">Media queue</h2>
            <p className="mt-1 text-sm text-slate-500">{queue.length} detected files</p>
          </div>
          <Badge>{queue.filter((item) => item.status === "queued").length} queued</Badge>
        </div>
        {loading ? (
          <div className="grid min-h-40 place-items-center">
            <Loader2 className="size-6 animate-spin text-brand-600" />
          </div>
        ) : queue.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3 font-semibold">File</th>
                  <th className="px-4 py-3 font-semibold">Type</th>
                  <th className="px-4 py-3 font-semibold">Size</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Caption</th>
                  <th className="px-4 py-3 font-semibold">Assigned Page</th>
                  <th className="px-4 py-3 font-semibold">Detected</th>
                  <th className="px-5 py-3 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {queue.map((item) => (
                  <tr key={item.id}>
                    <td className="max-w-xs px-5 py-4">
                      <div className="flex items-center gap-3">
                        <div className="grid size-9 shrink-0 place-items-center rounded-lg bg-slate-100 text-slate-600">
                          {item.media_type === "image" ? (
                            <FileImage className="size-4" />
                          ) : (
                            <Video className="size-4" />
                          )}
                        </div>
                        <div className="min-w-0">
                          <p className="truncate font-semibold">{item.filename}</p>
                          <p className="truncate text-xs text-slate-400" title={item.original_path}>
                            {item.original_path}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      <Badge>{item.media_type}</Badge>
                    </td>
                    <td className="px-4 py-4">
                      <Badge tone={item.caption_status === "saved" ? "green" : "slate"}>
                        {item.caption_status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-4 text-slate-500">{formatSize(item.size)}</td>
                    <td className="px-4 py-4">
                      <select
                        className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs font-semibold"
                        onChange={(event) =>
                          void updateItem(item, {
                            status: event.target.value as MediaItem["status"],
                          })
                        }
                        value={item.status}
                      >
                        {statuses.map((status) => (
                          <option key={status} value={status}>
                            {status.replace("_", " ")}
                          </option>
                        ))}
                      </select>
                      <Badge className="ml-2" tone={statusTone(item.status)}>
                        {item.status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-4">
                      <select
                        className="w-44 rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs"
                        onChange={(event) =>
                          void updateItem(item, {
                            assigned_page_id: event.target.value || null,
                          })
                        }
                        value={item.assigned_page?.page_id ?? ""}
                      >
                        <option value="">Unassigned</option>
                        {pages.map((page) => (
                          <option key={page.page_id} value={page.page_id}>
                            {page.page_name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-4 text-xs text-slate-500">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-4 text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          className="h-9 px-3"
                          onClick={() => navigate(`/captions?media=${item.id}`)}
                          variant="ghost"
                        >
                          <Sparkles className="size-4" />
                          {item.caption_status === "saved" ? "Edit" : "Generate"}
                        </Button>
                        <Button
                          aria-label={`Remove ${item.filename} from queue`}
                          className="h-9 px-3"
                          onClick={() => void removeItem(item)}
                          variant="ghost"
                        >
                          <Trash2 className="size-4" />
                          Remove
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-10 text-center">
            <FolderOpen className="mx-auto size-8 text-slate-300" />
            <p className="mt-3 font-semibold">Queue is empty</p>
            <p className="mt-1 text-sm text-slate-500">
              Save folders and choose Scan Now, or add a supported file to a monitored folder.
            </p>
          </div>
        )}
      </Card>
    </div>
  );
}
