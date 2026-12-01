# UrduGuard Multimodal

A Streamlit app that checks one image plus its caption for political content and sensitive text. It imports `src/preprocessing.py` (script detection and spelling normalisation) from the project root, so keep that file.

## The three checks

1. **Political and match.** Flags political content in the image, the caption or both, and judges whether image and caption match (match, partial, mismatch). A prominent banner appears when content is political and the pair mismatches (for example a cricket photo with an election caption, or an old photo passed off as new). Political content is a tag, not a harm: criticism of government, army, courts or police is never flagged as harmful.
2. **Image text.** The model reads any text in the image (Urdu script, Roman Urdu, English, mixed), translates it to English and classifies it.
3. **Caption.** The caption is classified with the same policy.

Findings use nine categories (scam, hate_incitement, threat_harassment, misinformation, dangerous_organisations, child_safety, ncii, self_harm, regulated_goods) with subcategory, severity, evidence quote, quoted or endorsed, and confidence. The policy is in `policy.py`.

Plain-Python rules (`apply_rules` in `pipeline.py`) then send content to a human for child safety, self-harm, blasphemy accusations, high-severity threats naming a person or place, any finding below 0.6 confidence, or when the model asks. Regex signals (`signals.py`) show links, phone numbers, CNIC, wallet mentions, money, urgency words, events and obfuscated spelling.

## Run locally

From the project root:

    python3 -m venv multimodal/.venv      # Python 3.10 or newer
    multimodal/.venv/bin/pip install -r multimodal/requirements.txt
    export ANTHROPIC_API_KEY=...
    multimodal/.venv/bin/python multimodal/make_samples.py
    multimodal/.venv/bin/streamlit run multimodal/app.py

Tests (no network): `cd multimodal && .venv/bin/python -m pytest test_pipeline.py`

Batch run over the synthetic samples (needs a key): `cd multimodal && .venv/bin/python run_samples.py`, which writes `results/sample_results.csv`.

The model defaults to `claude-haiku-5-5`; set `MODEL` to change it (for example `claude-opus-5-5`).

## Deploy on Streamlit Community Cloud

Create an app from this repo with main file `multimodal/app.py` and `multimodal/requirements.txt` as the requirements file. In **Settings > Secrets** add `ANTHROPIC_API_KEY = "your key"`. Each session is capped at 15 analyses.

## Limitations

- One model call per post, so there is no second opinion on a hard case.
- The model can misread Nastaliq script or small, blurred text; check the extracted text before trusting a finding.
- Recycled-photo detection is a judgement from the image alone, with no reverse image search.
- Sample images are synthetic and drawn with Pillow; they are a smoke test, not an evaluation set.
- Safety refusals from the model produce a human-review report instead of a verdict.
