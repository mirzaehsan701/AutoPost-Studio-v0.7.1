import { FormEvent, useEffect, useState } from "react";
import {
  Bot,
  CheckCircle2,
  Copy,
  Eye,
  EyeOff,
  KeyRound,
  Save,
} from "lucide-react";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { apiRequest } from "../lib/api";

type MetaSettings = {
  app_id: string;
  app_secret_configured: boolean;
  app_secret_masked: string | null;
  redirect_uri: string;
  graph_api_version: string;
  permissions: string[];
};

type CaptionSettings = {
  api_key_configured: boolean;
  api_key_masked: string | null;
  model_name: string;
  default_language: string;
  default_tone: string;
  default_hashtag_count: number;
};

const languages = ["English", "Roman Urdu", "Urdu", "Norwegian"];
const tones = [
  "Viral",
  "Professional",
  "Emotional",
  "Funny",
  "Product promotion",
  "Storytelling",
  "News style",
];

export function SettingsPage() {
  const [settings, setSettings] = useState<MetaSettings | null>(null);
  const [appId, setAppId] = useState("");
  const [appSecret, setAppSecret] = useState("");
  const [showSecret, setShowSecret] = useState(false);
  const [captionSettings, setCaptionSettings] = useState<CaptionSettings | null>(null);
  const [geminiKey, setGeminiKey] = useState("");
  const [showGeminiKey, setShowGeminiKey] = useState(false);
  const [captionLanguage, setCaptionLanguage] = useState("English");
  const [captionTone, setCaptionTone] = useState("Professional");
  const [hashtagCount, setHashtagCount] = useState(5);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<MetaSettings>("/settings/meta"),
      apiRequest<CaptionSettings>("/settings/captions"),
    ])
      .then(([metaData, captionData]) => {
        setSettings(metaData);
        setAppId(metaData.app_id);
        setCaptionSettings(captionData);
        setCaptionLanguage(captionData.default_language);
        setCaptionTone(captionData.default_tone);
        setHashtagCount(captionData.default_hashtag_count);
      })
      .catch((caught) =>
        setError(caught instanceof Error ? caught.message : "Unable to load settings."),
      );
  }, []);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiRequest<MetaSettings>("/settings/meta", {
        method: "PUT",
        body: JSON.stringify({
          app_id: appId,
          app_secret: appSecret || null,
        }),
      });
      setSettings(updated);
      setAppSecret("");
      setMessage("Meta application settings saved securely.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save settings.");
    } finally {
      setSaving(false);
    }
  };

  const saveCaptionSettings = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiRequest<CaptionSettings>("/settings/captions", {
        method: "PUT",
        body: JSON.stringify({
          gemini_api_key: geminiKey || null,
          default_language: captionLanguage,
          default_tone: captionTone,
          default_hashtag_count: hashtagCount,
        }),
      });
      setCaptionSettings(updated);
      setGeminiKey("");
      setMessage("Gemini and caption defaults saved securely.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save caption settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <p className="max-w-2xl text-sm leading-6 text-slate-500">
        Configure the Meta Developer App used for the official Facebook Login flow.
        The App Secret is encrypted before it is stored.
      </p>

      <Card className="max-w-3xl">
        <div className="flex items-center gap-3 border-b border-slate-100 p-5">
          <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
            <KeyRound className="size-5" />
          </div>
          <div>
            <h2 className="font-bold">Meta application</h2>
            <p className="text-sm text-slate-500">
              Graph API {settings?.graph_api_version ?? "loading"}
            </p>
          </div>
        </div>
        <form className="space-y-5 p-5" onSubmit={submit}>
          <label className="block">
            <span className="text-sm font-semibold text-slate-700">Meta App ID</span>
            <input
              className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
              onChange={(event) => setAppId(event.target.value)}
              placeholder="Your Meta App ID"
              required
              value={appId}
            />
          </label>

          <label className="block">
            <span className="flex items-center gap-2 text-sm font-semibold text-slate-700">
              Meta App Secret
              {settings?.app_secret_configured && <Badge tone="green">Configured</Badge>}
            </span>
            <div className="relative mt-2">
              <input
                autoComplete="new-password"
                className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 pr-11 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
                onChange={(event) => setAppSecret(event.target.value)}
                placeholder={
                  settings?.app_secret_configured
                    ? `Stored as ${settings.app_secret_masked}`
                    : "Your Meta App Secret"
                }
                type={showSecret ? "text" : "password"}
                value={appSecret}
              />
              <button
                aria-label={showSecret ? "Hide secret" : "Show secret"}
                className="absolute right-3 top-3 text-slate-400"
                onClick={() => setShowSecret((value) => !value)}
                type="button"
              >
                {showSecret ? <EyeOff className="size-5" /> : <Eye className="size-5" />}
              </button>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Leave blank to keep the existing encrypted secret.
            </p>
          </label>

          <div>
            <span className="text-sm font-semibold text-slate-700">OAuth Redirect URI</span>
            <div className="mt-2 flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
              <code className="min-w-0 flex-1 break-all text-xs text-slate-600">
                {settings?.redirect_uri ?? "Loading..."}
              </code>
              <button
                aria-label="Copy redirect URI"
                className="shrink-0 rounded-lg p-2 text-slate-500 hover:bg-white"
                onClick={() => {
                  if (settings?.redirect_uri) {
                    void navigator.clipboard.writeText(settings.redirect_uri);
                    setMessage("Redirect URI copied.");
                  }
                }}
                type="button"
              >
                <Copy className="size-4" />
              </button>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Add this exact value to Valid OAuth Redirect URIs in Meta for Developers.
            </p>
          </div>

          {error && <p className="text-sm font-medium text-red-600">{error}</p>}
          {message && (
            <p className="flex items-center gap-2 text-sm font-medium text-emerald-700">
              <CheckCircle2 className="size-4" />
              {message}
            </p>
          )}
          <Button disabled={saving}>
            <Save className="size-4" />
            {saving ? "Saving..." : "Save Meta settings"}
          </Button>
        </form>
      </Card>

      <Card className="max-w-3xl p-5">
        <h2 className="font-bold">Requested permissions</h2>
        <div className="mt-4 flex flex-wrap gap-2">
          {settings?.permissions.map((permission) => (
            <Badge key={permission}>{permission}</Badge>
          ))}
        </div>
        <p className="mt-4 text-sm leading-6 text-slate-500">
          Permissions beyond basic development access may require Meta App Review before
          people outside the app roles can authorize them.
        </p>
      </Card>

      <Card className="max-w-3xl">
        <div className="flex items-center gap-3 border-b border-slate-100 p-5">
          <div className="grid size-10 place-items-center rounded-xl bg-violet-50 text-violet-700">
            <Bot className="size-5" />
          </div>
          <div>
            <h2 className="font-bold">Gemini AI captions</h2>
            <p className="text-sm text-slate-500">
              {captionSettings?.model_name ?? "gemini-2.5-flash-lite"}
            </p>
          </div>
        </div>
        <form className="space-y-5 p-5" onSubmit={saveCaptionSettings}>
          <label className="block">
            <span className="flex items-center gap-2 text-sm font-semibold text-slate-700">
              Gemini API key
              {captionSettings?.api_key_configured && (
                <Badge tone="green">Configured</Badge>
              )}
            </span>
            <div className="relative mt-2">
              <input
                autoComplete="new-password"
                className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 pr-11 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
                onChange={(event) => setGeminiKey(event.target.value)}
                placeholder={
                  captionSettings?.api_key_configured
                    ? `Stored as ${captionSettings.api_key_masked}`
                    : "Google AI Studio API key"
                }
                type={showGeminiKey ? "text" : "password"}
                value={geminiKey}
              />
              <button
                aria-label={showGeminiKey ? "Hide Gemini key" : "Show Gemini key"}
                className="absolute right-3 top-3 text-slate-400"
                onClick={() => setShowGeminiKey((value) => !value)}
                type="button"
              >
                {showGeminiKey ? <EyeOff className="size-5" /> : <Eye className="size-5" />}
              </button>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Leave blank to keep the stored key. Without a key, captions use the local fallback.
            </p>
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <label>
              <span className="text-sm font-semibold text-slate-700">Default language</span>
              <select
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                onChange={(event) => setCaptionLanguage(event.target.value)}
                value={captionLanguage}
              >
                {languages.map((language) => <option key={language}>{language}</option>)}
              </select>
            </label>
            <label>
              <span className="text-sm font-semibold text-slate-700">Default tone</span>
              <select
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                onChange={(event) => setCaptionTone(event.target.value)}
                value={captionTone}
              >
                {tones.map((tone) => <option key={tone}>{tone}</option>)}
              </select>
            </label>
          </div>

          <label className="block">
            <span className="text-sm font-semibold text-slate-700">
              Default hashtags: {hashtagCount}
            </span>
            <input
              className="mt-2 w-full accent-brand-600"
              max="8"
              min="3"
              onChange={(event) => setHashtagCount(Number(event.target.value))}
              type="range"
              value={hashtagCount}
            />
          </label>

          {error && <p className="text-sm font-medium text-red-600">{error}</p>}
          {message && (
            <p className="flex items-center gap-2 text-sm font-medium text-emerald-700">
              <CheckCircle2 className="size-4" />
              {message}
            </p>
          )}
          <Button disabled={saving}>
            <Save className="size-4" />
            {saving ? "Saving..." : "Save caption settings"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
