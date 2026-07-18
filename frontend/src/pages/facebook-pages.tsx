import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Facebook,
  Link2,
  Loader2,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { API_URL, apiRequest } from "../lib/api";

type AvailablePage = {
  page_id: string;
  page_name: string;
  category: string | null;
  picture_url: string | null;
  tasks: string[];
  connected: boolean;
};

type ConnectedPage = {
  page_id: string;
  page_name: string;
  category: string | null;
  picture_url: string | null;
  token_expiry: string | null;
  connection_status: string;
  posting_enabled: boolean;
};

type PagesResponse = {
  oauth_ready: boolean;
  user_token_expired: boolean;
  available_pages: AvailablePage[];
  connected_pages: ConnectedPage[];
};

export function FacebookPagesPage() {
  const [data, setData] = useState<PagesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyPage, setBusyPage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [searchParams] = useSearchParams();

  const loadPages = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await apiRequest<PagesResponse>("/facebook/pages"));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load Pages.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPages();
  }, [loadPages]);

  const connectFacebook = () => {
    window.location.assign(`${API_URL}/auth/facebook/login`);
  };

  const connectPage = async (pageId: string) => {
    setBusyPage(pageId);
    setError(null);
    try {
      await apiRequest<ConnectedPage>("/facebook/pages/connect", {
        method: "POST",
        body: JSON.stringify({ page_id: pageId }),
      });
      await loadPages();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to connect Page.");
    } finally {
      setBusyPage(null);
    }
  };

  const disconnectPage = async (pageId: string) => {
    setBusyPage(pageId);
    try {
      await apiRequest<void>(`/facebook/pages/${pageId}`, { method: "DELETE" });
      await loadPages();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to disconnect Page.");
    } finally {
      setBusyPage(null);
    }
  };

  const togglePosting = async (page: ConnectedPage) => {
    setBusyPage(page.page_id);
    try {
      await apiRequest<ConnectedPage>(`/facebook/pages/${page.page_id}`, {
        method: "PATCH",
        body: JSON.stringify({ posting_enabled: !page.posting_enabled }),
      });
      await loadPages();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to update Page.");
    } finally {
      setBusyPage(null);
    }
  };

  const oauthStatus = searchParams.get("oauth");
  const oauthMessage = searchParams.get("message");

  return (
    <div className="space-y-6">
      <Card className="border-amber-200 bg-amber-50 p-4 shadow-none">
        <div className="flex gap-3">
          <AlertTriangle className="mt-0.5 size-5 shrink-0 text-amber-700" />
          <div>
            <p className="text-sm font-semibold text-amber-900">
              Facebook Pages only
            </p>
            <p className="mt-1 text-sm text-amber-800">
              This app supports Facebook Pages only. Personal profile automation is not supported.
            </p>
          </div>
        </div>
      </Card>

      {oauthStatus && (
        <Card
          className={`p-4 shadow-none ${
            oauthStatus === "success"
              ? "border-emerald-200 bg-emerald-50"
              : "border-red-200 bg-red-50"
          }`}
        >
          <p className="text-sm font-semibold">
            {oauthStatus === "success"
              ? "Facebook authorization completed. Select a Page below."
              : oauthMessage ?? "Facebook authorization was not completed."}
          </p>
        </Card>
      )}

      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <p className="max-w-2xl text-sm leading-6 text-slate-500">
          Authorize through Meta, then choose which managed Facebook Pages belong in this workspace.
        </p>
        <div className="flex gap-2">
          <Button onClick={() => void loadPages()} variant="secondary">
            <RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button disabled={data ? !data.oauth_ready : false} onClick={connectFacebook}>
            <Facebook className="size-4" />
            {data?.connected_pages.length ? "Reconnect Facebook" : "Connect Facebook"}
          </Button>
        </div>
      </div>

      {error && (
        <Card className="border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700 shadow-none">
          {error}
        </Card>
      )}

      {!loading && data && data.user_token_expired && (
        <Card className="border-amber-200 bg-amber-50 p-4 text-sm font-medium text-amber-800 shadow-none">
          Your Facebook login has expired. Click Reconnect Facebook to log in
          again and refresh your Pages.
        </Card>
      )}

      {!loading && data && !data.oauth_ready && (
        <Card className="p-5">
          <h2 className="font-bold">Meta app setup required</h2>
          <p className="mt-2 text-sm text-slate-500">
            Add your Meta App ID and App Secret in Settings before starting OAuth.
          </p>
        </Card>
      )}

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-bold">Connected Pages</h2>
          <Badge tone="green">
            {data?.connected_pages.filter((page) => page.connection_status === "active").length ?? 0} active
          </Badge>
        </div>
        {loading ? (
          <Card className="grid min-h-40 place-items-center">
            <Loader2 className="size-6 animate-spin text-brand-600" />
          </Card>
        ) : data?.connected_pages.length ? (
          <div className="grid gap-4 xl:grid-cols-2">
            {data.connected_pages.map((page) => (
              <Card className="p-5" key={page.page_id}>
                <div className="flex items-start gap-4">
                  {page.picture_url ? (
                    <img
                      alt=""
                      className="size-12 rounded-xl object-cover"
                      src={page.picture_url}
                    />
                  ) : (
                    <div className="grid size-12 place-items-center rounded-xl bg-blue-50 text-blue-600">
                      <Facebook className="size-6" />
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="truncate font-bold">{page.page_name}</h3>
                      <Badge tone={page.connection_status === "active" ? "green" : "slate"}>
                        {page.connection_status}
                      </Badge>
                    </div>
                    <p className="mt-1 text-sm text-slate-500">
                      {page.category ?? "Facebook Page"} · ID {page.page_id}
                    </p>
                  </div>
                </div>
                <div className="mt-5 flex flex-col justify-between gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center">
                  <label className="flex items-center gap-3 text-sm font-semibold text-slate-700">
                    <button
                      aria-checked={page.posting_enabled}
                      className={`relative h-6 w-11 rounded-full transition ${
                        page.posting_enabled ? "bg-brand-600" : "bg-slate-300"
                      }`}
                      disabled={
                        busyPage === page.page_id ||
                        page.connection_status !== "active"
                      }
                      onClick={() => void togglePosting(page)}
                      role="switch"
                    >
                      <span
                        className={`absolute top-1 size-4 rounded-full bg-white transition ${
                          page.posting_enabled ? "left-6" : "left-1"
                        }`}
                      />
                    </button>
                    Posting enabled
                  </label>
                  <div className="flex gap-2">
                    {page.connection_status !== "active" && (
                      <Button onClick={connectFacebook} variant="secondary">
                        <Link2 className="size-4" />
                        Reconnect
                      </Button>
                    )}
                    <Button
                      disabled={busyPage === page.page_id}
                      onClick={() => void disconnectPage(page.page_id)}
                      variant="ghost"
                    >
                      <Trash2 className="size-4" />
                      Disconnect
                    </Button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        ) : (
          <Card className="p-8 text-center">
            <Facebook className="mx-auto size-8 text-slate-300" />
            <p className="mt-3 font-semibold">No connected Pages yet</p>
            <p className="mt-1 text-sm text-slate-500">
              Connect Facebook, then select a managed Page.
            </p>
          </Card>
        )}
      </section>

      {!!data?.available_pages.length && (
        <section>
          <h2 className="mb-3 font-bold">Pages you manage</h2>
          <Card className="divide-y divide-slate-100">
            {data.available_pages.map((page) => (
              <div
                className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center"
                key={page.page_id}
              >
                <div className="flex items-center gap-3">
                  {page.picture_url ? (
                    <img alt="" className="size-10 rounded-xl object-cover" src={page.picture_url} />
                  ) : (
                    <div className="grid size-10 place-items-center rounded-xl bg-blue-50 text-blue-600">
                      <Facebook className="size-5" />
                    </div>
                  )}
                  <div>
                    <p className="text-sm font-semibold">{page.page_name}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      {page.category ?? "Facebook Page"} · {page.tasks.length} granted tasks
                    </p>
                  </div>
                </div>
                <Button
                  disabled={page.connected || busyPage === page.page_id}
                  onClick={() => void connectPage(page.page_id)}
                  variant={page.connected ? "secondary" : "primary"}
                >
                  {page.connected ? (
                    <CheckCircle2 className="size-4" />
                  ) : (
                    <Link2 className="size-4" />
                  )}
                  {page.connected ? "Connected" : "Add Page"}
                </Button>
              </div>
            ))}
          </Card>
        </section>
      )}
    </div>
  );
}
