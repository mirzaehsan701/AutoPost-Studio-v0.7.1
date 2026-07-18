import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, Server, XCircle } from "lucide-react";

import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Card } from "./ui/card";

type HealthResponse = {
  status: string;
  app: string;
  version: string;
  environment: string;
  database: string;
  timestamp: string;
};

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export function ApiHealthCard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/health`);
      if (!response.ok) throw new Error(`Backend returned ${response.status}`);
      setHealth((await response.json()) as HealthResponse);
    } catch (caught) {
      setHealth(null);
      setError(caught instanceof Error ? caught.message : "Backend unavailable");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  const online = health?.status === "healthy";

  return (
    <Card className="overflow-hidden">
      <div className="flex items-start justify-between gap-4 p-5">
        <div className="flex gap-3">
          <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-700">
            <Server className="size-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-ink">API health</p>
            <div className="mt-1 flex items-center gap-2">
              {online ? (
                <CheckCircle2 className="size-4 text-emerald-600" />
              ) : (
                <XCircle className="size-4 text-slate-400" />
              )}
              <span className="text-sm text-slate-500">
                {loading
                  ? "Checking backend..."
                  : online
                    ? "All systems operational"
                    : error ?? "Backend unavailable"}
              </span>
            </div>
          </div>
        </div>
        <Badge tone={online ? "green" : "slate"}>
          {loading ? "Checking" : online ? "Online" : "Offline"}
        </Badge>
      </div>
      <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/60 px-5 py-3">
        <p className="text-xs text-slate-500">
          {health
            ? `${health.environment} / DB ${health.database} / v${health.version}`
            : API_URL}
        </p>
        <Button
          aria-label="Refresh API status"
          className="h-8 px-2.5"
          disabled={loading}
          onClick={() => void checkHealth()}
          variant="ghost"
        >
          <RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} />
        </Button>
      </div>
    </Card>
  );
}
