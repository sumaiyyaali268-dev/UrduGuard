"""Deterministic signals from a piece of text: script, obfuscation, links, phones, money, urgency."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.preprocessing import detect_script, has_obfuscation, normalise  # noqa: E402

URL = re.compile(r"(?:https?://|www\.)\S+|\b[a-z0-9-]+\.(?:com|net|org|pk|me|ly|xyz|info|link)\b\S*", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?92[\s-]?|0)3\d{2}[\s-]?\d{7}(?!\d)")
CNIC = re.compile(r"(?<!\d)\d{5}-?\d{7}-?\d(?!\d)")
WALLET = re.compile(r"jazz\s?cash|easy\s?paisa|sada\s?pay|nayapay|\biban\b|\bPK\d{2}[A-Z]{4}\d{16}\b|account\s?(?:number|no)", re.I)
MONEY = re.compile(
    r"(?:\b(?:rs|pkr)\.?\s?[\d,]+(?:\.\d+)?|[\d,]+\s?(?:rs|pkr|rupay|rupees?|lakh|lac|hazar|hazaar|crore)\b"
    r"|\b(?:lakh|lac|hazar|hazaar)\b)",
    re.I,
)
URGENCY = ["aaj hi", "jaldi", "foran", "abhi", "last chance", "limited", "urgent", "hurry", "turant"]
EVENTS = ["eid", "ramzan", "ramadan", "psl", "muharram", "election", "flood", "11.11", "black friday", "hajj", "umrah"]


def _find(pattern: re.Pattern, text: str) -> list:
    return sorted({m.group(0).strip() for m in pattern.finditer(text)})


def _words(words: list, text: str) -> list:
    low = text.lower()
    return [w for w in words if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", low)]


def extract_signals(text: str) -> dict:
    """Return all signals for one text. Empty text gives empty signals."""
    text = text or ""
    norm = normalise(text)
    return {
        "script": detect_script(text) if text.strip() else "Unknown",
        "obfuscated": has_obfuscation(text),
        "normalised": norm,
        "urls": _find(URL, text),
        "phones": _find(PHONE, text),
        "cnic": _find(CNIC, text),
        "wallets": _find(WALLET, text),
        "money": _find(MONEY, text),
        "urgency": _words(URGENCY, norm),
        "events": _words(EVENTS, norm),
    }


def merge_signals(*sets: dict) -> dict:
    """Combine signals from several texts (caption and image text) into one view."""
    out = {"obfuscated": any(s["obfuscated"] for s in sets)}
    out["script"] = [s["script"] for s in sets if s["script"] != "Unknown"]
    for key in ("urls", "phones", "cnic", "wallets", "money", "urgency", "events"):
        out[key] = sorted({v for s in sets for v in s[key]})
    return out
