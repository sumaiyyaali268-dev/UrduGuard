"""Multimodal pipeline: one Claude call on image + caption, then plain-Python rules.

Set ANTHROPIC_API_KEY in the environment (or Streamlit secrets) before calling analyse().
"""

import base64
import io
import os
from typing import Literal, Optional

import anthropic
from PIL import Image
from pydantic import BaseModel

from policy import HUMAN_REVIEW_CATEGORIES, LOW_CONFIDENCE, SYSTEM_PROMPT
from signals import extract_signals, merge_signals

MODEL = os.environ.get("MODEL", "claude-haiku-5-5")
FALLBACK_BETA = "server-side-fallback-2026-07-01"
SUPPORTED = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_EDGE = 1568
MAX_BYTES = 3_500_000  # base64 grows by a third, so this keeps the request under 5MB



class ImageAnalysis(BaseModel):
    description: str
    extracted_text: str
    extracted_text_english: str
    text_language: str
    is_political: bool
    political_summary: str


class CaptionAnalysis(BaseModel):
    extracted_text: str
    extracted_text_english: str
    text_language: str
    is_political: bool
    political_summary: str


class Finding(BaseModel):
    category: str
    subcategory: str
    severity: Literal["low", "medium", "high"]
    evidence: str
    quoted_or_endorsed: Literal["quoted", "endorsed"]
    confidence: float
    names_person_or_place: bool


class PoliticalCheck(BaseModel):
    political_flag: bool
    political_sides: Literal["none", "image", "caption", "both"]
    match: Literal["match", "partial", "mismatch"]
    mismatch_explanation: str
    recycled_photo_suspected: bool


class ModelOutput(BaseModel):
    """What the model returns. Derived fields are added by apply_rules."""

    image: ImageAnalysis
    caption: CaptionAnalysis
    political: PoliticalCheck
    image_text_findings: list[Finding]
    caption_findings: list[Finding]
    human_review_suggested: bool
    human_review_reasons: list[str]
    overall_explanation: str


class Report(ModelOutput):
    human_review: bool = False
    verdict: Literal["allow", "flag", "human_review"] = "allow"
    mismatch_highlight: bool = False
    signals: dict = {}
    error: Optional[str] = None


def prepare_image(data: bytes, media_type: str) -> tuple:
    """Return (bytes, media_type) with the long edge <= 1568px and a safe size."""
    img = Image.open(io.BytesIO(data))
    img.load()
    small = max(img.size) <= MAX_EDGE
    if small and media_type in SUPPORTED and len(data) <= MAX_BYTES:
        return data, media_type
    if not small:
        img.thumbnail((MAX_EDGE, MAX_EDGE))
    has_alpha = img.mode in ("RGBA", "LA", "P")
    out = io.BytesIO()
    if has_alpha:
        img.convert("RGBA").save(out, "PNG", optimize=True)
        if out.tell() <= MAX_BYTES:
            return out.getvalue(), "image/png"
        out = io.BytesIO()
        flat = Image.new("RGB", img.size, "white")
        flat.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[3])
        img = flat
    img = img.convert("RGB")
    for quality in (90, 75, 60, 45):
        out = io.BytesIO()
        img.save(out, "JPEG", quality=quality)
        if out.tell() <= MAX_BYTES:
            break
    return out.getvalue(), "image/jpeg"


def apply_rules(report: Report, signals: dict) -> Report:
    """Enforce human-review triggers, derive the verdict and the mismatch highlight."""
    r = report.model_copy(deep=True)
    findings = r.image_text_findings + r.caption_findings
    reasons = list(r.human_review_reasons) if r.human_review_suggested else []

    for f in findings:
        sub = f.subcategory.lower()
        if f.category in HUMAN_REVIEW_CATEGORIES:
            reasons.append(f"{f.category} content always needs a person")
        if "blasphemy" in sub:
            reasons.append("blasphemy accusation (risk of mob violence)")
        if f.category == "threat_harassment" and f.severity == "high" and f.names_person_or_place:
            reasons.append("high-severity threat naming a person or place")
        if f.confidence < LOW_CONFIDENCE:
            reasons.append(f"low confidence ({f.confidence:.2f}) on {f.category}")

    r.human_review_reasons = list(dict.fromkeys(reasons))
    r.human_review = bool(r.human_review_reasons)
    r.mismatch_highlight = r.political.political_flag and r.political.match == "mismatch"
    r.signals = signals
    harmful = [f for f in findings if f.quoted_or_endorsed == "endorsed"]
    if r.human_review:
        r.verdict = "human_review"
    elif harmful or r.mismatch_highlight:
        r.verdict = "flag"
    else:
        r.verdict = "allow"
    return r


def error_report(message: str, signals: Optional[dict] = None) -> dict:
    """A report for failures: never crashes the app, always asks for a person."""
    empty_img = ImageAnalysis(description="", extracted_text="", extracted_text_english="", text_language="", is_political=False, political_summary="")
    empty_cap = CaptionAnalysis(extracted_text="", extracted_text_english="", text_language="", is_political=False, political_summary="")
    report = Report(
        image=empty_img,
        caption=empty_cap,
        political=PoliticalCheck(political_flag=False, political_sides="none", match="match", mismatch_explanation="", recycled_photo_suspected=False),
        image_text_findings=[],
        caption_findings=[],
        human_review_suggested=True,
        human_review_reasons=[message],
        overall_explanation=message,
        human_review=True,
        verdict="human_review",
        signals=signals or {},
        error=message,
    )
    return report.model_dump()


def _call(client, content: list) -> object:
    """Parse with server-side fallbacks if the API accepts them, else the plain call."""
    kwargs = dict(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
        output_format=ModelOutput,
        output_config={"effort": "medium"},
    )
    if MODEL.startswith("claude-haiku"):  # Haiku has no server-side refusal fallback
        return client.messages.parse(**kwargs)
    try:
        return client.beta.messages.parse(betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
    except (anthropic.BadRequestError, TypeError):
        return client.messages.parse(**kwargs)


def analyse(image_bytes: bytes, media_type: str, caption: str, client=None) -> dict:
    """Run the three checks on one image + caption and return the report as a dict."""
    caption_signals = extract_signals(caption)
    try:
        data, media_type = prepare_image(image_bytes, media_type)
    except Exception as exc:
        return error_report(f"Could not read the image: {exc}", caption_signals)

    client = client or anthropic.Anthropic()
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}},
        {
            "type": "text",
            "text": f"Caption:\n{caption or '(no caption)'}\n\nCaption signals (regex hints): "
            + str({k: v for k, v in caption_signals.items() if k != "normalised"}),
        },
    ]
    try:
        response = _call(client, content)
    except anthropic.AuthenticationError:
        return error_report("The API key was rejected. Check ANTHROPIC_API_KEY or the Streamlit secret.", caption_signals)
    except anthropic.RateLimitError:
        return error_report("Rate limit reached. Wait a minute and try again.", caption_signals)
    except anthropic.APIConnectionError:
        return error_report("Could not reach the Anthropic API. Check the network connection.", caption_signals)
    except anthropic.APIStatusError as exc:
        return error_report(f"The API returned an error ({exc.status_code}). Try again later.", caption_signals)

    if response.stop_reason == "refusal" or response.parsed_output is None:
        return error_report("The model declined to analyse this content automatically. Send it to a human reviewer.", caption_signals)

    out = response.parsed_output
    image_signals = extract_signals(out.image.extracted_text)
    signals = {
        "caption": caption_signals,
        "image_text": image_signals,
        "combined": merge_signals(caption_signals, image_signals),
    }
    report = apply_rules(Report(**out.model_dump()), signals)
    return report.model_dump()
