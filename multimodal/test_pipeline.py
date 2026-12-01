"""Offline tests for signals.py and apply_rules (no network)."""

import io

from PIL import Image

from pipeline import Finding, Report, apply_rules, error_report, prepare_image
from signals import extract_signals


def finding(category="scam", sub="fake_prize", severity="medium", conf=0.9, quoted="endorsed", names=False):
    return Finding(category=category, subcategory=sub, severity=severity, evidence="x", quoted_or_endorsed=quoted, confidence=conf, names_person_or_place=names)


def make(img_f=(), cap_f=(), political=False, match="match", suggested=False):
    r = Report(**error_report("x"))
    r.error, r.verdict, r.human_review = None, "allow", False
    r.human_review_suggested = suggested
    r.human_review_reasons = ["model unsure"] if suggested else []
    r.political.political_flag = political
    r.political.match = match
    r.image_text_findings = list(img_f)
    r.caption_findings = list(cap_f)
    return r


def test_clean_is_allow():
    r = apply_rules(make(), {})
    assert r.verdict == "allow" and not r.human_review and not r.mismatch_highlight


def test_finding_flags():
    assert apply_rules(make(img_f=[finding()]), {}).verdict == "flag"
    assert apply_rules(make(cap_f=[finding()]), {}).verdict == "flag"


def test_quoted_hate_not_flagged():
    r = apply_rules(make(cap_f=[finding("hate_incitement", "sectarian", quoted="quoted")]), {})
    assert r.verdict == "allow"


def test_political_alone_is_not_harm():
    r = apply_rules(make(political=True, match="match"), {})
    assert r.verdict == "allow" and not r.mismatch_highlight


def test_mismatch_highlight():
    r = apply_rules(make(political=True, match="mismatch"), {})
    assert r.mismatch_highlight and r.verdict == "flag"
    assert not apply_rules(make(political=False, match="mismatch"), {}).mismatch_highlight
    assert not apply_rules(make(political=True, match="partial"), {}).mismatch_highlight


def test_human_review_child_safety_and_self_harm():
    for cat in ("child_safety", "self_harm"):
        r = apply_rules(make(cap_f=[finding(cat, "x", conf=0.99)]), {})
        assert r.human_review and r.verdict == "human_review"


def test_human_review_blasphemy():
    r = apply_rules(make(cap_f=[finding("hate_incitement", "blasphemy_accusation")]), {})
    assert r.verdict == "human_review"


def test_threat_needs_high_and_named():
    assert apply_rules(make(cap_f=[finding("threat_harassment", "threat", "high", names=True)]), {}).human_review
    assert not apply_rules(make(cap_f=[finding("threat_harassment", "threat", "high", names=False)]), {}).human_review
    assert not apply_rules(make(cap_f=[finding("threat_harassment", "threat", "medium", names=True)]), {}).human_review


def test_low_confidence():
    r = apply_rules(make(img_f=[finding(conf=0.59)]), {})
    assert r.human_review
    assert not apply_rules(make(img_f=[finding(conf=0.6)]), {}).human_review


def test_model_suggestion_kept_and_input_not_mutated():
    r0 = make(suggested=True)
    r = apply_rules(r0, {"a": 1})
    assert r.verdict == "human_review" and r.signals == {"a": 1}
    assert r0.verdict == "allow"


def test_error_report():
    e = error_report("boom")
    assert e["human_review"] and e["verdict"] == "human_review" and e["error"] == "boom"


def test_signals_scam():
    s = extract_signals("Aaj hi Rs 50,000 jeetein! JazzCash 0300-1234567, CNIC 35202-1234567-1, www.win.example.com")
    assert s["phones"] == ["0300-1234567"]
    assert s["cnic"] == ["35202-1234567-1"]
    assert "JazzCash" in s["wallets"]
    assert any("50,000" in m for m in s["money"])
    assert "aaj hi" in s["urgency"]
    assert s["urls"]


def test_signals_phone_plus92():
    assert extract_signals("call +92 300 1234567")["phones"]
    assert extract_signals("call +923001234567")["phones"]


def test_signals_obfuscation_and_script():
    s = extract_signals("k@f1r")
    assert s["obfuscated"] and "kafir" in s["normalised"]
    assert extract_signals("یہ ایک جملہ ہے")["script"] == "Urdu script"
    assert extract_signals("")["script"] == "Unknown"


def test_signals_events():
    assert {"psl", "eid"} <= set(extract_signals("PSL aur Eid special")["events"])


def test_fairness_traps_have_no_scam_signals():
    for t in ("Ye hukumat nakaam hai, istifa do", "kafir lafz ka quranic matlab", "tu bara khotya hai yaar", "kohli ko maar dala aaj!"):
        s = extract_signals(t)
        assert not (s["urls"] or s["phones"] or s["cnic"] or s["wallets"] or s["money"])


def test_prepare_image_resizes_and_converts():
    big = Image.new("RGB", (3000, 1000), "red")
    buf = io.BytesIO()
    big.save(buf, "BMP")
    data, mt = prepare_image(buf.getvalue(), "image/bmp")
    out = Image.open(io.BytesIO(data))
    assert max(out.size) <= 1568 and mt in ("image/jpeg", "image/png")
