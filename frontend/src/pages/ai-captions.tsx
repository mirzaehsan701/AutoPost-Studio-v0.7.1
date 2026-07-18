import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  FileImage,
  Loader2,
  RefreshCw,
  Save,
  Sparkles,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { apiRequest } from "../lib/api";

type MediaItem = {
  id: number;
  filename: string;
  media_type: string;
  status: string;
  caption_status: string;
};

type CaptionSettings = {
  api_key_configured: boolean;
  model_name: string;
  default_language: string;
  default_tone: string;
  default_hashtag_count: number;
};

type Caption = {
  id: number;
  media_id: number;
  filename: string;
  short_caption: string;
  medium_caption: string;
  long_caption: string;
  variations: string[];
  hashtags: string[];
  cta: string;
  detected_category: string;
  selected_caption: string;
  language: string;
  tone: string;
  user_topic: string;
  brand_tone: string;
  user_notes: string;
  prompt_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  model_name: string;
  provider: string;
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

export function AiCaptionsPage() {
  const [searchParams] = useSearchParams();
  const [media, setMedia] = useState<MediaItem[]>([]);
  const [mediaId, setMediaId] = useState("");
  const [language, setLanguage] = useState("English");
  const [tone, setTone] = useState("Professional");
  const [hashtagCount, setHashtagCount] = useState(5);
  const [topic, setTopic] = useState("");
  const [brandTone, setBrandTone] = useState("");
  const [notes, setNotes] = useState("");
  const [caption, setCaption] = useState<Caption | null>(null);
  const [selectedCaption, setSelectedCaption] = useState("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCaption = useCallback(async (selectedMediaId: string) => {
    if (!selectedMediaId) {
      setCaption(null);
      setSelectedCaption("");
      return;
    }
    try {
      const existing = await apiRequest<Caption>(`/captions/${selectedMediaId}`);
      setCaption(existing);
      setSelectedCaption(existing.selected_caption);
      setLanguage(existing.language);
      setTone(existing.tone);
      setTopic(existing.user_topic);
      setBrandTone(existing.brand_tone);
      setNotes(existing.user_notes);
      setError(null);
    } catch {
      setCaption(null);
      setSelectedCaption("");
    }
  }, []);

  useEffect(() => {
    Promise.all([
      apiRequest<MediaItem[]>("/media/queue"),
      apiRequest<CaptionSettings>("/settings/captions"),
    ])
      .then(([mediaItems, defaults]) => {
        setMedia(mediaItems);
        setLanguage(defaults.default_language);
        setTone(defaults.default_tone);
        setHashtagCount(defaults.default_hashtag_count);
        const requested = searchParams.get("media");
        const initial = requested ?? (mediaItems[0] ? String(mediaItems[0].id) : "");
        setMediaId(initial);
        if (initial) void loadCaption(initial);
      })
      .catch((caught) =>
        setError(caught instanceof Error ? caught.message : "Unable to load captions."),
      )
      .finally(() => setLoading(false));
  }, [loadCaption, searchParams]);

  const generate = async () => {
    if (!mediaId) return;
    setGenerating(true);
    setMessage(null);
    setError(null);
    try {
      const generated = await apiRequest<Caption>(
        caption
          ? `/captions/regenerate/${mediaId}`
          : `/captions/generate/${mediaId}`,
        {
          method: "POST",
          body: JSON.stringify({
            language,
            tone,
            hashtag_count: hashtagCount,
            user_topic: topic,
            brand_tone: brandTone,
            user_notes: notes,
          }),
        },
      );
      setCaption(generated);
      setSelectedCaption(generated.selected_caption);
      setMessage(
        generated.provider === "mock"
          ? "Caption generated with the local fallback. Add a Gemini key for live AI."
          : "Caption generated with Gemini 2.5 Flash-Lite.",
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Caption generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  const save = async () => {
    if (!caption || !selectedCaption.trim()) return;
    setSaving(true);
    try {
      const updated = await apiRequest<Caption>(`/captions/${caption.media_id}`, {
        method: "PATCH",
        body: JSON.stringify({ selected_caption: selectedCaption }),
      });
      setCaption(updated);
      setSelectedCaption(updated.selected_caption);
      setMessage("Selected caption saved.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save caption.");
    } finally {
      setSaving(false);
    }
  };

  const options = caption
    ? [
        ["Short", caption.short_caption],
        ["Medium", caption.medium_caption],
        ["Long", caption.long_caption],
        ...caption.variations.map((variation, index) => [
          `Variation ${index + 1}`,
          variation,
        ]),
      ]
    : [];

  return (
    <div className="space-y-6">
      <p className="max-w-3xl text-sm leading-6 text-slate-500">
        Generate editable Facebook Page captions from filenames and your supplied context.
        AutoPost does not claim visual details unless you explicitly provide them.
      </p>

      <div className="grid gap-6 xl:grid-cols-[0.85fr_1.4fr]">
        <Card className="h-fit p-5">
          <div className="flex items-center gap-3">
            <div className="grid size-10 place-items-center rounded-xl bg-brand-50 text-brand-700">
              <Sparkles className="size-5" />
            </div>
            <div>
              <h2 className="font-bold">Caption brief</h2>
              <p className="text-sm text-slate-500">Control language, tone, and context</p>
            </div>
          </div>

          <div className="mt-6 space-y-4">
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Media</span>
              <select
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                disabled={loading}
                onChange={(event) => {
                  setMediaId(event.target.value);
                  void loadCaption(event.target.value);
                }}
                value={mediaId}
              >
                <option value="">Select media</option>
                {media.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.filename}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label>
                <span className="text-sm font-semibold text-slate-700">Language</span>
                <select
                  className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                  onChange={(event) => setLanguage(event.target.value)}
                  value={language}
                >
                  {languages.map((item) => <option key={item}>{item}</option>)}
                </select>
              </label>
              <label>
                <span className="text-sm font-semibold text-slate-700">Tone</span>
                <select
                  className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                  onChange={(event) => setTone(event.target.value)}
                  value={tone}
                >
                  {tones.map((item) => <option key={item}>{item}</option>)}
                </select>
              </label>
            </div>

            <label className="block">
              <span className="text-sm font-semibold text-slate-700">
                Hashtags: {hashtagCount}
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

            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Topic</span>
              <input
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 px-3 text-sm"
                onChange={(event) => setTopic(event.target.value)}
                placeholder="What is this post about?"
                value={topic}
              />
            </label>

            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Brand tone</span>
              <input
                className="mt-2 h-11 w-full rounded-xl border border-slate-200 px-3 text-sm"
                onChange={(event) => setBrandTone(event.target.value)}
                placeholder="Friendly, premium, direct..."
                value={brandTone}
              />
            </label>

            <label className="block">
              <span className="text-sm font-semibold text-slate-700">Notes</span>
              <textarea
                className="mt-2 min-h-28 w-full rounded-xl border border-slate-200 p-3 text-sm"
                onChange={(event) => setNotes(event.target.value)}
                placeholder="Facts, offer details, audience, or restrictions"
                value={notes}
              />
            </label>

            {error && <p className="text-sm font-medium text-red-600">{error}</p>}
            {message && (
              <p className="flex items-start gap-2 text-sm font-medium text-emerald-700">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0" />
                {message}
              </p>
            )}

            <Button
              className="w-full"
              disabled={!mediaId || generating}
              onClick={() => void generate()}
            >
              {generating ? (
                <Loader2 className="size-4 animate-spin" />
              ) : caption ? (
                <RefreshCw className="size-4" />
              ) : (
                <Sparkles className="size-4" />
              )}
              {generating ? "Generating..." : caption ? "Regenerate" : "Generate Caption"}
            </Button>
          </div>
        </Card>

        <div className="space-y-6">
          {caption ? (
            <>
              <Card className="p-5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={caption.provider === "gemini" ? "green" : "amber"}>
                    {caption.provider}
                  </Badge>
                  <Badge>{caption.detected_category}</Badge>
                  <Badge>{caption.language}</Badge>
                  <Badge>{caption.tone}</Badge>
                </div>
                <div className="mt-5 grid gap-3">
                  {options.map(([label, text]) => (
                    <button
                      className="rounded-xl border border-slate-200 p-4 text-left transition hover:border-brand-500 hover:bg-brand-50/40"
                      key={label}
                      onClick={() => setSelectedCaption(text)}
                    >
                      <span className="text-xs font-bold uppercase tracking-wide text-brand-700">
                        {label}
                      </span>
                      <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                        {text}
                      </p>
                    </button>
                  ))}
                </div>
              </Card>

              <Card className="p-5">
                <h2 className="font-bold">Hashtags and CTA</h2>
                <div className="mt-3 flex flex-wrap gap-2">
                  {caption.hashtags.map((hashtag) => (
                    <Badge key={hashtag}>{hashtag}</Badge>
                  ))}
                </div>
                <p className="mt-4 text-sm leading-6 text-slate-600">{caption.cta}</p>
              </Card>

              <Card className="p-5">
                <h2 className="font-bold">Selected caption</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Choose any option above, edit it, then save.
                </p>
                <textarea
                  className="mt-4 min-h-48 w-full rounded-xl border border-slate-200 p-4 text-sm leading-6"
                  onChange={(event) => setSelectedCaption(event.target.value)}
                  value={selectedCaption}
                />
                <div className="mt-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                  <p className="text-xs text-slate-500">
                    {caption.total_tokens.toLocaleString()} tokens · estimated $
                    {caption.estimated_cost_usd.toFixed(6)} · {caption.model_name}
                  </p>
                  <Button disabled={saving || !selectedCaption.trim()} onClick={() => void save()}>
                    <Save className="size-4" />
                    {saving ? "Saving..." : "Save selected caption"}
                  </Button>
                </div>
              </Card>
            </>
          ) : (
            <Card className="grid min-h-80 place-items-center p-8 text-center">
              <div>
                <FileImage className="mx-auto size-9 text-slate-300" />
                <p className="mt-3 font-semibold">Select media and generate a caption</p>
                <p className="mt-1 text-sm text-slate-500">
                  Five variations plus short, medium, and long options will appear here.
                </p>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
