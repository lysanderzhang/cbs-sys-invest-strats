"""Validate and package the local Homework 7 handoff."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from unicodedata import normalize
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
NAME = "HW7_Hanyu_Zhang_FINCB9339"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-reviewed", action="store_true",
                        help="Record the current PDF only after visually inspecting every page.")
    args = parser.parse_args()
    pdf = ROOT / "report/main.pdf"
    pages = PdfReader(pdf).pages
    first = pages[0].extract_text()
    assert all(label in first for label in ("Summary of answers", "1(a)", "1(b)", "1(c)", "205"))
    perf = pd.read_csv(ROOT / "results/tables/performance.csv")
    main_rows = perf.query('period == "Full"').iloc[:3]
    for value in main_rows[["cagr_pct", "volatility_pct", "sharpe", "mdd_pct"]].to_numpy().ravel():
        assert f"{value:.5f}" in first, f"Missing first-page metric: {value}"
    text = normalize("NFKC", "\n".join(page.extract_text() for page in pages))
    assert all(f"Figure {number}." in text for number in range(1, 5))
    for label in ("first rebalance", "Portfolio construction", "Permanent portfolio choice",
                  "Sources and reproduction"):
        assert label in text, f"Missing report section: {label}"
    source = ROOT / "report/main.tex"
    assert "@@" not in source.read_text()
    verified = json.loads((ROOT / "results/verification/independent.json").read_text())
    assert verified["all_checks_passed"]
    manifest = json.loads((ROOT / "data/manifest.json").read_text())
    for relative, record in manifest["files"].items():
        assert sha(ROOT / relative) == record["sha256"]

    digest = sha(pdf)
    page_numbers = list(range(1, len(pages) + 1))
    review = ROOT / "results/verification/pdf_visual_review.json"
    review_record = {"pdf_sha256": digest, "pages_inspected": page_numbers, "visual_review": "passed"}
    if args.record_reviewed:
        write_json(review, review_record)
    if not review.exists() or json.loads(review.read_text()) != review_record:
        raise ValueError("The current PDF needs a recorded visual review")

    submission = ROOT / "submission"
    submission.mkdir(exist_ok=True)
    final_pdf = submission / f"{NAME}.pdf"
    shutil.copy2(pdf, final_pdf)
    shutil.copy2(source, submission / f"{NAME}.tex")
    write_json(submission / "verification_summary.json", {
        "report_pages": len(pages),
        "common_holding_months": verified["months"],
        "hw5_dual_benchmark_months_reconstructed": verified["benchmark_months_reconstructed"],
        "independent_scalar_comparisons": verified["scalar_comparisons"],
        "all_subquestions_answered": True,
        "frozen_input_hashes_verified": True,
        "final_pdf_sha256": digest,
        "primary_risk_parity_universe": "Eight risky Homework 5 ETFs. Nine-asset SHV sensitivity included.",
        "capital_and_timing": "Unlevered, long-only, same 205 months, signal through prior month-end.",
    })
    (submission / "CONTENTS.md").write_text(f"""# Homework 7 submission

- `{NAME}.pdf` is the complete {len(pages)}-page write-up with first-page answers, derivations, a worked rebalance, and four figures.
- `{NAME}.tex` is a convenience copy. The canonical source is `report/main.tex`.
- `research_project.zip` contains the self-contained offline implementation, frozen inputs, report, and verification outputs.
- `research_manifest.json` records the archive members' SHA-256 hashes.
- `verification_summary.json` summarizes the numerical checks and PDF review.

The PDF is the homework write-up.
""")
    files = [ROOT / name for name in ("README.md", "hw7.pdf", ".gitignore",
                                      "pyproject.toml", "requirements-lock.txt")]
    for directory in ("data", "results", "src"):
        files.extend(p for p in (ROOT / directory).rglob("*")
                     if p.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in p.parts))
    files.extend([source, ROOT / "report/template.tex", final_pdf,
                  submission / "verification_summary.json", submission / "CONTENTS.md"])
    files.sort()
    digests = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    write_json(submission / "research_manifest.json", digests)
    archive = submission / "research_project.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=8) as zip_file:
        for p in files:
            zip_file.write(p, Path("homework7") / p.relative_to(ROOT))
        zip_file.write(submission / "research_manifest.json", "homework7/submission/research_manifest.json")
    with ZipFile(archive) as zip_file:
        assert zip_file.testzip() is None
        for relative, expected in digests.items():
            assert hashlib.sha256(zip_file.read(f"homework7/{relative}")).hexdigest() == expected
    print(f"Packaged {len(pages)} reviewed pages and {len(files)} verified research files.")


if __name__ == "__main__":
    main()
