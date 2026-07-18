import { useEffect, useState } from "react";
import { History } from "lucide-react";

import { Badge } from "../components/ui/badge";
import { Card } from "../components/ui/card";
import { apiRequest } from "../lib/api";

type HistoryItem = {
  id: number;
  filename: string;
  page_name: string;
  meta_post_id: string | null;
  status: string;
  published_at: string | null;
  error_message: string | null;
  created_at: string;
};

function tone(status: string) {
  if (status === "scheduled_on_facebook" || status === "published") return "green";
  if (status === "failed") return "red";
  return "slate";
}

function label(status: string) {
  if (status === "scheduled_on_facebook") return "scheduled on Facebook";
  return status;
}

export function HistoryPage() {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<HistoryItem[]>("/history")
      .then(setItems)
      .catch((caught) =>
        setError(caught instanceof Error ? caught.message : "Unable to load history."),
      );
  }, []);

  return (
    <div className="space-y-6">
      <p className="max-w-2xl text-sm leading-6 text-slate-500">
        Every push to Facebook is recorded here, including the Facebook post ID
        and the exact publish time handled by Facebook's servers.
      </p>

      {error && (
        <Card className="border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700 shadow-none">
          {error}
        </Card>
      )}

      <Card>
        <div className="flex items-center gap-3 border-b border-slate-100 p-5">
          <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
            <History className="size-5" />
          </div>
          <div>
            <h2 className="font-bold">Post history</h2>
            <p className="text-sm text-slate-500">{items.length} record(s)</p>
          </div>
        </div>

        {items.length === 0 && (
          <p className="p-5 text-sm text-slate-500">
            No posts yet. Run AutoPilot from Smart Schedule.
          </p>
        )}
        {items.map((item) => (
          <div
            className="flex items-center justify-between gap-3 border-b border-slate-50 px-5 py-3.5"
            key={item.id}
          >
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-slate-800">
                {item.filename}
              </p>
              <p className="truncate text-xs text-slate-500">
                {item.page_name}
                {item.meta_post_id ? ` · post ${item.meta_post_id}` : ""}
                {item.error_message ? ` · ${item.error_message}` : ""}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              {item.published_at && (
                <span className="text-sm text-slate-600">
                  {new Date(item.published_at).toLocaleString([], {
                    month: "short",
                    day: "numeric",
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              )}
              <Badge tone={tone(item.status)}>{label(item.status)}</Badge>
            </div>
          </div>
        ))}
      </Card>
    </div>
  );
}
