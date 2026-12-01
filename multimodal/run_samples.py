"""Run every case in samples/cases.csv through the pipeline and write expected vs actual."""

import mimetypes
from pathlib import Path

import pandas as pd

from pipeline import analyse

HERE = Path(__file__).parent


def yes(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes")


def main():
    cases = pd.read_csv(HERE / "samples" / "cases.csv", keep_default_na=False)
    rows = []
    for _, c in cases.iterrows():
        path = HERE / "samples" / c["image"]
        r = analyse(path.read_bytes(), mimetypes.guess_type(path.name)[0], c["caption"])
        rows.append({
            "id": c["id"],
            "expected_political": c["expected_political"],
            "actual_political": r["political"]["political_flag"],
            "expected_match": c["expected_match"],
            "actual_match": r["political"]["match"],
            "expected_image_flag": c["expected_image_flag"],
            "actual_image_flag": any(f["quoted_or_endorsed"] == "endorsed" for f in r["image_text_findings"]),
            "expected_caption_flag": c["expected_caption_flag"],
            "actual_caption_flag": any(f["quoted_or_endorsed"] == "endorsed" for f in r["caption_findings"]),
            "verdict": r["verdict"],
            "mismatch_highlight": r["mismatch_highlight"],
            "error": r["error"] or "",
        })
        print(c["id"], r["verdict"], r["error"] or "")
    out = pd.DataFrame(rows)
    (HERE / "results").mkdir(exist_ok=True)
    out.to_csv(HERE / "results" / "sample_results.csv", index=False)
    pairs = [("expected_political", "actual_political"), ("expected_match", "actual_match"),
             ("expected_image_flag", "actual_image_flag"), ("expected_caption_flag", "actual_caption_flag")]
    for e, a in pairs:
        ok = sum(str(x).lower() == str(y).lower() for x, y in zip(out[e], out[a]))
        print(f"{a}: {ok}/{len(out)} agree with expected")


if __name__ == "__main__":
    main()
