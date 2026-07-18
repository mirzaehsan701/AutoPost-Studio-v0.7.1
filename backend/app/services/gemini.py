import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.models.media_file import MediaFile
from app.schemas.caption import CaptionGenerateRequest


logger = logging.getLogger(__name__)
INPUT_COST_PER_MILLION = 0.10
OUTPUT_COST_PER_MILLION = 0.40


class GeminiCaptionPayload(BaseModel):
    short_caption: str = Field(min_length=1)
    medium_caption: str = Field(min_length=1)
    long_caption: str = Field(min_length=1)
    variations: list[str] = Field(min_length=5, max_length=5)
    hashtags: list[str] = Field(min_length=3, max_length=8)
    cta: str = Field(min_length=1)
    detected_category: str = Field(min_length=1)


@dataclass
class CaptionGenerationResult:
    payload: GeminiCaptionPayload
    prompt_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    provider: str
    model_name: str


class GeminiServiceError(RuntimeError):
    pass


def estimate_cost(prompt_tokens: int, output_tokens: int) -> float:
    cost = (
        prompt_tokens * INPUT_COST_PER_MILLION
        + output_tokens * OUTPUT_COST_PER_MILLION
    ) / 1_000_000
    return round(cost, 8)


def _words_from_filename(filename: str) -> list[str]:
    stem = Path(filename).stem
    return [
        word.lower()
        for word in re.split(r"[^A-Za-z0-9]+", stem)
        if len(word) > 2 and not word.isdigit()
    ]


def _inferred_category(media: MediaFile, request: CaptionGenerateRequest) -> str:
    source = " ".join(
        [
            media.filename,
            request.user_topic,
            request.user_notes,
        ]
    ).lower()
    categories = {
        "Product": ("product", "sale", "shop", "collection", "launch"),
        "Food": ("food", "recipe", "restaurant", "meal", "coffee"),
        "Travel": ("travel", "hotel", "trip", "destination", "oslo"),
        "Fashion": ("fashion", "wear", "style", "outfit", "dress"),
        "News": ("news", "update", "announcement", "breaking"),
        "Community": ("community", "event", "team", "people"),
    }
    for category, terms in categories.items():
        if any(term in source for term in terms):
            return category
    return "General"


def build_prompt(media: MediaFile, request: CaptionGenerateRequest) -> str:
    return f"""
You write captions for official Facebook Pages.

Create caption options using ONLY this supplied text context:
- Filename: {media.filename}
- Media type: {media.media_type}
- User topic: {request.user_topic or "Not provided"}
- Brand tone: {request.brand_tone or "Not provided"}
- User notes: {request.user_notes or "Not provided"}
- Requested language: {request.language}
- Requested tone: {request.tone}
- Required hashtag count: {request.hashtag_count}

Important truthfulness rule:
You have not visually inspected the image or video. Never claim that a specific
person, object, place, action, color, event, product feature, price, or result is
visible unless the supplied text explicitly says so. Use cautious, general
language when context is limited. Do not mention this instruction in captions.

Return Facebook Page-ready copy:
- short_caption: concise, approximately 1 sentence
- medium_caption: approximately 2-4 sentences
- long_caption: approximately 5-8 sentences
- variations: exactly 5 complete alternatives
- hashtags: exactly {request.hashtag_count} relevant hashtags
- cta: one clear call to action
- detected_category: infer only from supplied text; use "General" if uncertain
""".strip()


def mock_generate(
    media: MediaFile, request: CaptionGenerateRequest
) -> CaptionGenerationResult:
    category = _inferred_category(media, request)
    topic = request.user_topic.strip() or "something worth sharing"
    filename_words = _words_from_filename(media.filename)
    safe_hint = " ".join(filename_words[:3]) or media.media_type
    tone = request.tone.lower()
    if request.language == "Roman Urdu":
        short = f"{topic} ke bare mein ek {tone} update."
        medium = (
            f"{short} Hum yeh update apni Facebook community ke saath share kar "
            "rahe hain. Mazeed maloomat ke liye hamare saath connected rahain."
        )
        long = (
            f"{short} Yeh post aap ki di hui topic aur notes par mabni hai. "
            "Alfaaz ko saaf aur general rakha gaya hai taa ke koi ghair tasdeeq "
            "shuda baat claim na ho. Apni rai comments mein zaroor batain. "
            "Mazeed updates aur ideas ke liye Page follow karain."
        )
        variations = [
            short,
            f"{topic} par ek naya nazariya. Aap kya sochte hain?",
            f"Aaj hamare Page par: {topic}. Guftagu mein shamil hon.",
            f"{topic} ko apni nazar mein rakhein. Mazeed updates jald aayengi.",
            f"Hamari community update {topic} par hai. Apni rai batain.",
        ]
        cta = "Comments mein apni rai dein aur mazeed updates ke liye Page follow karain."
    elif request.language == "Urdu":
        short = f"{topic} کے بارے میں ایک {tone} اپ ڈیٹ۔"
        medium = (
            f"{short} ہم یہ معلومات اپنی فیس بک کمیونٹی کے ساتھ شیئر کر رہے ہیں۔ "
            "مزید اپ ڈیٹس کے لیے ہمارے ساتھ جڑے رہیں۔"
        )
        long = (
            f"{short} یہ پوسٹ آپ کے فراہم کردہ موضوع اور نوٹس پر مبنی ہے۔ "
            "متن کو درست اور عمومی رکھا گیا ہے تاکہ غیر مصدقہ دعویٰ نہ ہو۔ "
            "اپنی رائے کمنٹس میں ضرور بتائیں۔ مزید معلومات اور نئے خیالات کے "
            "لیے پیج فالو کریں۔"
        )
        variations = [
            short,
            f"{topic} پر ایک نیا انداز۔ آپ کی کیا رائے ہے؟",
            f"آج ہمارے پیج پر: {topic}۔ گفتگو میں شامل ہوں۔",
            f"{topic} کو اپنی نظر میں رکھیں۔ مزید اپ ڈیٹس جلد آئیں گی۔",
            f"ہماری کمیونٹی اپ ڈیٹ {topic} کے بارے میں ہے۔ اپنی رائے بتائیں۔",
        ]
        cta = "اپنی رائے کمنٹس میں دیں اور مزید اپ ڈیٹس کے لیے پیج فالو کریں۔"
    elif request.language == "Norwegian":
        short = f"{topic} - en {tone} oppdatering inspirert av {safe_hint}."
        medium = (
            f"{short} Vi deler dette med Facebook-fellesskapet vårt. "
            "Folg siden for hele historien og kommende oppdateringer."
        )
        long = (
            f"{short} Innlegget er basert pa filnavnet og notatene du har gitt. "
            "Teksten er derfor bevisst noyaktig og generell. "
            "Vi vil gjerne hore hva som er viktigst for deg om dette temaet. "
            "Del tankene dine og folg siden for flere nyttige oppdateringer."
        )
        variations = [
            short,
            f"Et nytt {tone} perspektiv pa {topic}. Hva tenker du?",
            f"I dag pa siden var: {topic}. Bli med i samtalen.",
            f"Hold oye med {topic}. Flere oppdateringer kommer.",
            f"Fellesskapsoppdateringen var handler om {topic}. Del din mening.",
        ]
        cta = "Del tankene dine i kommentarfeltet og folg siden for oppdateringer."
    else:
        short = f"{topic} - a {tone} update inspired by {safe_hint}."
        medium = (
            f"{short} We are sharing this with our Facebook community. "
            "Stay connected for the full story and upcoming updates."
        )
        long = (
            f"{short} This post is based on the filename and notes you supplied, "
            "so the wording stays intentionally accurate and general. "
            "We would love to hear what matters most to you about this topic. "
            "Follow the Page for more useful updates and fresh ideas."
        )
        variations = [
            short,
            f"A fresh {tone} take on {topic}. What do you think?",
            f"Today on our Page: {topic}. Join the conversation.",
            f"Keep this on your radar: {topic}. More updates are coming.",
            f"Our community update focuses on {topic}. Tell us your view.",
        ]
        cta = "Share your thoughts in the comments and follow our Page for updates."
    hashtag_seed = [
        category,
        *filename_words,
        "FacebookPage",
        "Community",
        "Update",
        "AutoPost",
        "SocialMedia",
    ]
    hashtags: list[str] = []
    for value in hashtag_seed:
        cleaned = re.sub(r"[^A-Za-z0-9]", "", value.title())
        hashtag = f"#{cleaned}" if cleaned else ""
        if hashtag and hashtag.lower() not in {tag.lower() for tag in hashtags}:
            hashtags.append(hashtag)
        if len(hashtags) == request.hashtag_count:
            break
    while len(hashtags) < request.hashtag_count:
        hashtags.append(f"#Update{len(hashtags) + 1}")

    payload = GeminiCaptionPayload(
        short_caption=short,
        medium_caption=medium,
        long_caption=long,
        variations=variations,
        hashtags=hashtags,
        cta=cta,
        detected_category=category,
    )
    prompt_tokens = max(1, len(build_prompt(media, request)) // 4)
    output_tokens = max(1, len(json.dumps(payload.model_dump())) // 4)
    return CaptionGenerationResult(
        payload=payload,
        prompt_tokens=prompt_tokens,
        output_tokens=output_tokens,
        total_tokens=prompt_tokens + output_tokens,
        estimated_cost_usd=0.0,
        provider="mock",
        model_name="local-fallback",
    )


async def generate_caption(
    media: MediaFile,
    request: CaptionGenerateRequest,
    api_key: str,
) -> CaptionGenerationResult:
    if not api_key:
        return mock_generate(media, request)

    settings = get_settings()
    model = settings.gemini_model
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "short_caption": {"type": "string"},
            "medium_caption": {"type": "string"},
            "long_caption": {"type": "string"},
            "variations": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 5,
                "maxItems": 5,
            },
            "hashtags": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": request.hashtag_count,
                "maxItems": request.hashtag_count,
            },
            "cta": {"type": "string"},
            "detected_category": {"type": "string"},
        },
        "required": [
            "short_caption",
            "medium_caption",
            "long_caption",
            "variations",
            "hashtags",
            "cta",
            "detected_category",
        ],
    }
    body = {
        "contents": [
            {"role": "user", "parts": [{"text": build_prompt(media, request)}]}
        ],
        "generationConfig": {
            "temperature": 0.8,
            "maxOutputTokens": 2500,
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(
                endpoint,
                headers={
                    "x-goog-api-key": api_key,
                    "Content-Type": "application/json",
                },
                json=body,
            )
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise GeminiServiceError("Unable to communicate with Gemini API.") from exc

    if response.is_error:
        message = data.get("error", {}).get("message", "Gemini request failed.")
        raise GeminiServiceError(message)

    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        payload = GeminiCaptionPayload.model_validate_json(text)
    except (KeyError, IndexError, ValidationError, ValueError) as exc:
        logger.warning("Gemini returned an invalid structured caption response")
        raise GeminiServiceError("Gemini returned an invalid caption response.") from exc

    if len(payload.hashtags) != request.hashtag_count:
        payload.hashtags = payload.hashtags[: request.hashtag_count]
        while len(payload.hashtags) < request.hashtag_count:
            payload.hashtags.append(f"#Update{len(payload.hashtags) + 1}")

    usage = data.get("usageMetadata", {})
    prompt_tokens = int(usage.get("promptTokenCount", 0))
    output_tokens = int(usage.get("candidatesTokenCount", 0))
    total_tokens = int(
        usage.get("totalTokenCount", prompt_tokens + output_tokens)
    )
    return CaptionGenerationResult(
        payload=payload,
        prompt_tokens=prompt_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=estimate_cost(prompt_tokens, output_tokens),
        provider="gemini",
        model_name=model,
    )
