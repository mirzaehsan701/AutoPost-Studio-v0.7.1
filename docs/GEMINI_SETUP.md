# Gemini AI caption setup

Phase 4 generates editable Facebook Page captions with Gemini 2.5 Flash-Lite.
It does not publish captions or media to Facebook.

## Create an API key

1. Open [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Create an API key for a Google Cloud project.
3. Open **Settings** in AutoPost Studio.
4. Enter the key under **Gemini AI captions** and save.

The key is encrypted before it is stored in SQLite. It can also be supplied as
`GEMINI_API_KEY` in `backend/.env`. A key saved in Settings takes precedence.
The full key is never returned to the frontend or written to application logs.

The configured model is:

```text
gemini-2.5-flash-lite
```

## Missing-key fallback

If no Gemini key is configured, AutoPost Studio uses a deterministic local mock
generator. It produces all required fields and supported languages so the
caption workflow remains usable. The result is labeled `mock` and its API cost
is `$0`.

## Caption inputs

The generator uses:

- Filename
- Media type
- Selected language and tone
- User topic
- Brand tone
- User notes

Phase 4 does not upload or visually analyze the local image/video. The prompt
explicitly prevents claims about people, objects, places, actions, colors,
prices, product features, or results unless the user supplies those facts.

## Output

Each media item stores:

- Short, medium, and long captions
- Five variations
- Three to eight hashtags
- Call to action
- Inferred text category
- Editable selected caption
- Input, output, and total token counts
- Estimated API cost
- Provider and model

Regeneration updates the media item's existing caption workspace. Editing and
saving changes only the selected final caption; generated alternatives remain
available.

## Cost estimate

AutoPost Studio uses the standard Gemini 2.5 Flash-Lite text rates documented
by Google on June 15, 2026:

- Input: `$0.10` per 1 million tokens
- Output: `$0.40` per 1 million tokens

The estimate is:

```text
(input_tokens × 0.10 + output_tokens × 0.40) / 1,000,000
```

It is informational and can differ from the final Google Cloud bill because
pricing, free-tier eligibility, taxes, cached tokens, and billing rules can
change. Check Google's current pricing before relying on the estimate.

## Official references

- [Gemini models](https://ai.google.dev/gemini-api/docs/models)
- [Structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
