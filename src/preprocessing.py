"""Preprocessing for Urdu, Roman Urdu and code-mixed posts.

The original post is always kept unchanged. These helpers add extra columns
that describe the text, so the evaluation can compare results by script and
show where spelling tricks were used.
"""

import re
import unicodedata

URDU_RANGE = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-z]")

# Letters people swap for numbers or symbols to dodge keyword filters.
LEET = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"}

# A small list of common English words, used only to spot code-mixing.
ENGLISH_HINTS = {
    "the", "you", "are", "is", "i", "swear", "literally", "office", "life", "hell",
    "sale", "off", "available", "delivery", "link", "click", "bonus", "agree",
    "annoying", "please", "sorry", "love", "hate", "bro", "dear", "congrats",
}


def detect_script(text: str) -> str:
    """Return 'Urdu script', 'Roman Urdu', 'Code-mixed' or 'Unknown'."""
    urdu = len(URDU_RANGE.findall(text))
    latin = len(LATIN.findall(text))
    if urdu == 0 and latin == 0:
        return "Unknown"
    if urdu and latin:
        return "Code-mixed"
    if urdu:
        return "Urdu script"
    words = re.findall(r"[a-z]+", text.lower())
    english = sum(1 for w in words if w in ENGLISH_HINTS)
    return "Code-mixed" if english >= 2 else "Roman Urdu"


def normalise(text: str) -> str:
    """Undo common obfuscation so one meaning is not split across spellings.

    - lower-case Latin text
    - join spaced-out letters: 'W h a t s A p p' -> 'whatsapp'
    - undo number/symbol swaps inside words: 'k@f1r' -> 'kafir'
    - shorten stretched letters: 'inaaaam' -> 'inaam'
    - unify Arabic and Urdu forms of ی and ک, remove diacritics
    """
    t = unicodedata.normalize("NFC", text).lower()
    t = re.sub(r"[ً-ٰٟ]", "", t)
    t = t.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک")
    t = re.sub(r"\b(?:[a-z] ){2,}[a-z]\b", lambda m: m.group(0).replace(" ", ""), t)

    def fix_word(word: str) -> str:
        if re.search(r"[a-z]", word) and re.search(r"[0-9@$]", word):
            return "".join(LEET.get(c, c) for c in word)
        return word

    t = " ".join(fix_word(w) for w in t.split(" "))
    t = re.sub(r"(.)\1{2,}", r"\1\1", t)
    return t


def has_obfuscation(text: str) -> bool:
    """True if normalising changed the Latin letters of the post."""
    return re.sub(r"\s", "", text.lower()) != re.sub(r"\s", "", normalise(text)) and bool(LATIN.search(text))


def add_features(df):
    """Add detected_script, normalised_post and obfuscated columns to a DataFrame."""
    df = df.copy()
    df["detected_script"] = df["post"].map(detect_script)
    df["normalised_post"] = df["post"].map(normalise)
    df["obfuscated"] = df["post"].map(has_obfuscation)
    return df
