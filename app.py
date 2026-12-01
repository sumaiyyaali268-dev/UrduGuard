"""Streamlit app: check one image + caption for political content, mismatch and sensitive content."""

import csv
import json
import mimetypes
from pathlib import Path

import streamlit as st

from pipeline import analyse

HERE = Path(__file__).parent
SAMPLES = HERE / "samples"
MAX_ANALYSES = 15

st.set_page_config(page_title="UrduGuard Multimodal", page_icon="🛡️", layout="wide")


def get_client():
    """Use the Streamlit secret if there is one, else the default credential lookup."""
    import anthropic

    try:
        key = st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        return anthropic.Anthropic()
    return anthropic.Anthropic(api_key=key)


def banner(text: str, colour: str, size: str = "1.2rem"):
    st.markdown(
        f"<div style='background:{colour};color:white;padding:14px 18px;border-radius:8px;"
        f"font-size:{size};font-weight:600;margin:8px 0'>{text}</div>",
        unsafe_allow_html=True,
    )


def chips(label: str, values: list):
    if values:
        st.markdown(f"**{label}:** " + " ".join(f"`{v}`" for v in values))


def show_findings(findings: list):
    if not findings:
        st.success("No sensitive content found.")
    for f in findings:
        st.markdown(
            f"**{f['category']}** / {f['subcategory']}: severity **{f['severity']}**, "
            f"{f['quoted_or_endorsed']}, confidence {f['confidence']:.2f}"
        )
        st.caption(f"Evidence: {f['evidence']}")


def load_samples() -> list:
    path = SAMPLES / "cases.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


st.title("UrduGuard Multimodal")
st.write(
    "Upload an image and its caption. Three checks run in one model call: "
    "(a) political content and whether image and caption match, (b) text inside the image, "
    "(c) the caption. Political content is a tag, not a harm."
)

if "count" not in st.session_state:
    st.session_state.count = 0

samples = load_samples()
choice = st.selectbox("Demo sample (optional)", ["None"] + [f"{s['id']}: {s['note']}" for s in samples]) if samples else "None"
sample = next((s for s in samples if choice.startswith(s["id"] + ":")), None)

left, right = st.columns(2)
with left:
    upload = st.file_uploader("Image", type=["jpg", "jpeg", "png", "webp", "gif"])
    image_bytes, media_type = None, None
    if upload:
        image_bytes, media_type = upload.getvalue(), upload.type or mimetypes.guess_type(upload.name)[0]
    elif sample and (SAMPLES / sample["image"]).exists():
        image_bytes = (SAMPLES / sample["image"]).read_bytes()
        media_type = mimetypes.guess_type(sample["image"])[0]
    if image_bytes:
        st.image(image_bytes, use_container_width=True)
with right:
    default = sample["caption"] if sample and not upload else ""
    caption = st.text_area("Caption (Urdu script, Roman Urdu, English or mixed)", value=default, height=160, key=f"cap_{choice}")
    go = st.button("Analyse", type="primary", disabled=image_bytes is None)

if go:
    if st.session_state.count >= MAX_ANALYSES:
        st.error(f"Session limit of {MAX_ANALYSES} analyses reached. Reload the page to start again.")
    else:
        with st.spinner("Analysing..."):
            st.session_state.report = analyse(image_bytes, media_type, caption, client=get_client())
        st.session_state.count += 1

report = st.session_state.get("report")
if report:
    st.divider()
    if report.get("error"):
        st.error(report["error"])
    verdict = report["verdict"]
    colour = {"allow": "#2e7d32", "flag": "#ef6c00", "human_review": "#c62828"}[verdict]
    banner(f"Verdict: {verdict.replace('_', ' ').upper()}", colour, "1.5rem")
    st.write(report["overall_explanation"])


    if report["mismatch_highlight"]:
        banner(
            "POLITICAL CONTENT + IMAGE/CAPTION MISMATCH: " + (report["political"]["mismatch_explanation"] or "check the pairing"),
            "#b71c1c",
            "1.4rem",
        )

    if report["human_review_reasons"]:
        st.subheader("Why a person should look")
        for reason in report["human_review_reasons"]:
            st.markdown(f"- {reason}")

    a, b, c = st.columns(3)
    pol = report["political"]
    with a:
        st.subheader("(a) Political and match")
        st.markdown(f"Political: **{'yes' if pol['political_flag'] else 'no'}** ({pol['political_sides']})")
        st.markdown(f"Match: **{pol['match']}**")
        if pol["mismatch_explanation"]:
            st.caption(pol["mismatch_explanation"])
        if pol["recycled_photo_suspected"]:
            st.warning("Recycled or old photo suspected.")
        st.caption("Image: " + report["image"]["description"])
        if report["image"]["political_summary"]:
            st.caption("Image politics: " + report["image"]["political_summary"])
        if report["caption"]["political_summary"]:
            st.caption("Caption politics: " + report["caption"]["political_summary"])
    with b:
        st.subheader("(b) Image text")
        img = report["image"]
        st.text_area("Extracted text", img["extracted_text"] or "(none)", height=100, disabled=True)
        st.text_area("English", img["extracted_text_english"] or "(none)", height=100, disabled=True)
        show_findings(report["image_text_findings"])
    with c:
        st.subheader("(c) Caption")
        cap = report["caption"]
        if cap["extracted_text_english"]:
            st.caption("English: " + cap["extracted_text_english"])
        show_findings(report["caption_findings"])

    sig = report["signals"].get("combined")
    if sig:
        st.subheader("Signals")
        chips("Links", sig["urls"])
        chips("Phones", sig["phones"])
        chips("CNIC", sig["cnic"])
        chips("Wallets", sig["wallets"])
        chips("Money", sig["money"])
        chips("Urgency", sig["urgency"])
        chips("Events", sig["events"])
        chips("Script", sig["script"])
        if sig["obfuscated"]:
            st.markdown("**Obfuscated spelling detected**")

    raw = json.dumps(report, indent=2, ensure_ascii=False)
    with st.expander("Raw JSON"):
        st.code(raw, language="json")
    st.download_button("Download JSON", raw, file_name="report.json", mime="application/json")

st.caption(f"Analyses this session: {st.session_state.count}/{MAX_ANALYSES}")
