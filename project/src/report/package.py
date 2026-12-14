#!/usr/bin/env python
"""Verify and package the final project write-up and pitch into project/submission/.

Usage (repository root), after build_report.py, build_pitch_assets.py and both tectonic builds:
    "$HOME/.venvs/sys-inv/bin/python" project/src/report/package.py [--record-reviewed]

--record-reviewed writes report/visual_review.json for the current PDFs. Use it only after
rendering every page to PNG and inspecting it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

REP = C.REP
SUB = C.PROJECT / "submission"
NAME = "Project_Hanyu_Zhang_FINCB9339"
PITCH_NAME = "Project_Pitch_Hanyu_Zhang_FINCB9339"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def overfull(log: Path):
    vals = [float(x) for x in re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide", log.read_text(errors="ignore"))]
    return max(vals) if vals else 0.0


def hand_typed_decimals(path: Path):
    text = path.read_text()
    if "\\begin{document}" in text:
        text = text.split("\\begin{document}")[1]
    out = []
    for line in text.splitlines():
        line = line.split("%")[0] if "\\%" not in line else line
        line = re.sub(r"\\(?:texttt|path)\{[^}]*\}", "", line)
        line = re.sub(r"@@\w+@@", "", line)
        line = re.sub(r"\\includegraphics\[[^\]]*\]\{[^}]*\}", "", line)
        line = re.sub(r"\\(?:Large|footnotesize|scriptsize|small|tiny|large)", "", line)
        line = re.sub(r"\d*\.\d+(?=\\(?:textwidth|linewidth|columnwidth)|\s*(?:cm|pt|mm|em|ex)\b)", "", line)
        line = re.sub(r"\\(?:vskip|vspace|hspace|hskip)\s*-?\d*\.?\d+\s*\w*", "", line)
        line = re.sub(r"\\chart\{[\d.]+\}", "", line)
        out += re.findall(r"(?<![\w\\.])\d+\.\d+", line)
    return out


README_TEMPLATE = Path(__file__).resolve().parent / "README_RUN.template.md"
RESULT_DIRS = ("S1", "D1", "D1b", "D1c", "D2", "D2x", "D3_sensitivity", "D4_retro", "D5_context")
MAX_REPORT_PAGES, MAX_PITCH_SLIDES = 17, 22
RESULTS_INCLUDED = ", ".join(f"`project/results/{name}/`" for name in RESULT_DIRS) + "."


def render_readme(wb_sha: str, wb_included: bool, results_included: str = RESULTS_INCLUDED) -> str:
    """README_RUN.md text: README_RUN.template.md with its three {{...}} fields filled."""
    status = "included in this archive" if wb_included else "NOT included (size over 25 MB); place it at that path before running"
    return (README_TEMPLATE.read_text().replace("{{WORKBOOK_SHA256}}", wb_sha)
            .replace("{{WORKBOOK_STATUS}}", status).replace("{{RESULTS_INCLUDED}}", results_included))


def text_of(pdf: Path, pages=None):
    r = PdfReader(pdf)
    sel = r.pages if pages is None else [r.pages[i] for i in pages]
    text = " ".join(p.extract_text() for p in sel)
    return " ".join(unicodedata.normalize("NFKC", text).replace("−", "-").split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record-reviewed", action="store_true")
    args = ap.parse_args()
    rpdf, ppdf = REP / "main.pdf", REP / "pitch/Investor_Presentation.pdf"
    rtex, ptex = REP / "main.tex", REP / "pitch/Investor_Presentation.tex"
    checks = {}
    assert "@@" not in rtex.read_text()
    checks["no_unfilled_report_tokens"] = True
    tpl_hand = hand_typed_decimals(REP / "template.tex")
    pit_hand = hand_typed_decimals(ptex)
    checks["hand_typed_decimals_template_tex"] = tpl_hand
    checks["hand_typed_decimals_pitch_tex"] = pit_hand
    assert not tpl_hand and not pit_hand, (tpl_hand, pit_hand)

    m = pd.read_csv(C.D2 / "metrics.csv")
    r = m[(m.series == "P2 base") & (m.window == "heldout") & (m.cost_bp == 0)].iloc[0]
    triple = (f"{r.ann_return_arith:.5f}", f"{r.sharpe_rf0:.5f}", f"{abs(r.max_drawdown):.5f}")
    assert triple == ("0.08756", "1.45826", "0.03683"), triple
    first = text_of(rpdf, [0])
    assert all(t in first for t in triple), "headline triple missing on report page 1"
    slide1 = text_of(ppdf, [0])
    pitch_triple = (f"{100 * r.ann_return_arith:.2f}%", f"{r.sharpe_rf0:.2f}", f"{100 * abs(r.max_drawdown):.2f}%")
    assert all(t in slide1 for t in pitch_triple), "headline triple missing on slide 1"
    checks["headline_triple_recomputed_from_metrics_csv"] = list(triple)
    checks["headline_triple_on_report_page1_and_slide1"] = True

    rt, pt = text_of(rpdf), text_of(ppdf)
    pitch_words = " ".join(pt.split())
    for label in ("Summary of answers", "Reproduction", "synthetic-leg turnover proxy", "Sequential risk estimation"):
        assert label in rt, label
    for label in ("The ask: a staged pilot mandate", "synthetic-leg turnover proxy", "delay hypothesis was not supported"):
        assert label in pitch_words, label
    assert "R4, proposed" not in rt
    assert "References" in text_of(ppdf, [-1]), "pitch sources should be on the final slide"
    assert not re.search(r"(?:results/|figures/|project/src/|\.csv\b|PROGRESS\.md)", pt)
    checks["pitch_sources_at_end_without_repository_paths"] = True
    primary = pd.read_csv(C.D2 / "comparisons.csv").query("tier == 'primary'").set_index("id")
    assert set(primary.index) == {"H-b(1)", "H-b(2)"}
    assert primary.at["H-b(1)", "sharpe_diff_ci_lo"] < 0 < primary.at["H-b(1)", "sharpe_diff_ci_hi"]
    assert primary.at["H-b(2)", "sharpe_diff_ci_lo"] > 0
    for row in primary.itertuples():
        for value in (row.sharpe_diff_point, row.sharpe_diff_ci_lo, row.sharpe_diff_ci_hi):
            assert f"{value:.5f}" in first, value
    delay = pd.read_csv(C.D2 / "hf_pitch_test.csv").set_index("statistic").loc["sharpe_rf0"]
    assert delay.D_ci_hi < 0 and f"{delay.D_point:.5f}" in first
    checks["primary_intervals_and_delay_direction"] = True
    checks["required_labels_present"] = True
    for claim in ("The inversion gate failed", "The calendar spread improved Sharpe",
                  "The delay hypothesis failed", "Parameter sensitivity", "Disclosure of AI assistance"):
        assert claim in rt, claim
    subperiods = pd.read_csv(C.RES / "D4_retro/subperiod_metrics.csv").set_index("window")
    for window in ("ex_2020", "2022-01_2024-05"):
        sharpe = subperiods.at[window, "sharpe_rf0"]
        assert f"{sharpe:.5f}" in rt and f"{sharpe:.2f}" in pt, window
    legs = pd.read_csv(C.RES / "D4_retro/leg_attribution_subperiods.csv").set_index("window")
    for leg in ("f30", "f90", "spy"):
        amount = legs.at["2022-01_2024-05", f"contrib_{leg}_ann"]
        assert f"{amount:.5f}" in rt and f"{100*amount:.2f}" in pt, leg
    assert "$1m" in pt and "$10m" in pt and "loss budget" in pt.lower()
    checks["subperiod_sharpes_and_late_leg_contributions"] = True
    # D5 portfolio context (retrospective, descriptive): headline numbers recomputed from results/D5_context
    d5 = C.RES / "D5_context"
    bm = pd.read_csv(d5 / "blends_monthly.csv")
    blend = lambda win, w: bm[(bm.window == win) & ((bm.w - w).abs() < 1e-12)].iloc[0]  # noqa: E731
    ho0, ho20, va0, va20 = blend("heldout", 0), blend("heldout", 0.2), blend("validation", 0), blend("validation", 0.2)
    boot = pd.read_csv(d5 / "bootstrap_blend20_vs_spy.csv").set_index("window")
    cond = pd.read_csv(d5 / "conditions.csv")
    vix_hi = cond[(cond.condition == "vix") & (cond.bucket == "vix>25") & (cond.window == "full")].iloc[0]
    episodes = pd.read_csv(d5 / "stress_episodes.csv")
    # facts the text states must still hold in the CSVs
    for win in ("design", "validation", "heldout", "full"):
        b0, b20 = blend(win, 0), blend(win, 0.2)
        assert b20.max_drawdown > b0.max_drawdown and b20.worst_month > b0.worst_month, win
        assert b20.cvar5_daily > b0.cvar5_daily and b20.downside_beta_monthly < b0.downside_beta_monthly, win
        assert b20.ann_return_arith < b0.ann_return_arith, win
        assert (b20.sharpe_rf0 > b0.sharpe_rf0) == (win != "validation"), win
    assert boot.at["validation", "ci_hi"] < 0 < boot.at["heldout", "ci_lo"]
    assert (episodes.blend20_maxdd > episodes.spy_maxdd).all()
    assert (episodes.p2_ret > episodes.spy_ret).sum() == len(episodes) - 1
    report_d5 = [ho20.sharpe_rf0, ho20.max_drawdown, ho0.max_drawdown, va0.sharpe_rf0, va20.sharpe_rf0,
                 boot.at["heldout", "sharpe_diff_point"], boot.at["heldout", "ci_lo"], boot.at["heldout", "ci_hi"]]
    for value in report_d5:
        assert f"{value:.5f}" in first, ("D5 number missing on report page 1", value)
    for value in report_d5 + [boot.at["validation", "sharpe_diff_point"], boot.at["validation", "ci_lo"],
                              boot.at["validation", "ci_hi"], vix_hi.ann_mean]:
        assert f"{value:.5f}" in rt, ("D5 number missing in report", value)
    assert "Why P2 is interesting: portfolio context and conditions" in rt
    assert "Retrospective and descriptive" in rt and "not a timing rule" in rt
    for text in (f"{ho0.sharpe_rf0:.2f}", f"{ho20.sharpe_rf0:.2f}", f"{100 * ho20.max_drawdown:.2f}%",
                 f"{100 * ho0.max_drawdown:.2f}%", f"{boot.at['heldout', 'sharpe_diff_point']:.2f}",
                 f"{boot.at['heldout', 'ci_lo']:.2f}", f"{boot.at['heldout', 'ci_hi']:.2f}",
                 f"{va0.sharpe_rf0:.2f}", f"{va20.sharpe_rf0:.2f}", f"{100 * vix_hi.ann_mean:.2f}%"):
        assert text in pt, ("D5 number missing in pitch", text)
    assert "When the spread earned and when it bled" in pitch_words and "not a timing rule" in pitch_words
    checks["d5_blend_bootstrap_conditions_in_report_and_pitch"] = True

    # near-zero totals: the P1 held-out share must not appear
    assert "895%" not in rt and "895%" not in pt
    checks["no_share_of_total_for_near_zero_window"] = True

    nm = pd.read_csv(REP / "number_map.csv")
    assert nm.token.is_unique
    assert nm[["source", "selector", "shown"]].notna().all().all()
    assert all((C.PROJECT / name).is_file() for name in nm.source.unique())
    assert nm.loc[nm.token.str.contains("[", regex=False), "used_in"].notna().all()
    checks["number_map_rows"] = int(len(nm))
    checks["number_map_tokens_used_in_documents"] = int((nm.used_in.fillna("") != "").sum())
    ro, po = overfull(REP / "main.log"), overfull(REP / "pitch/Investor_Presentation.log")
    checks["max_overfull_hbox_pt_report"] = ro
    checks["max_overfull_hbox_pt_pitch"] = po
    assert ro < 3 and po < 3, (ro, po)
    for log in (rpdf.with_suffix(".log"), ppdf.with_suffix(".log")):
        assert not re.search(r"Overfull \\vbox|undefined references|Missing character:", log.read_text()), log

    rp, pp = PdfReader(rpdf), PdfReader(ppdf)
    assert len(rp.pages) <= MAX_REPORT_PAGES and len(pp.pages) <= MAX_PITCH_SLIDES, (len(rp.pages), len(pp.pages))
    checks["page_limits"] = {"report_pages": len(rp.pages), "max_report_pages": MAX_REPORT_PAGES,
                             "pitch_slides": len(pp.pages), "max_pitch_slides": MAX_PITCH_SLIDES}
    review = REP / "visual_review.json"
    rec = {"report_pdf_sha256": sha(rpdf), "pitch_pdf_sha256": sha(ppdf),
           "report_pages_inspected": list(range(1, len(rp.pages) + 1)),
           "pitch_slides_inspected": list(range(1, len(pp.pages) + 1)),
           "visual_review": "passed",
           "method": "Every rebuilt PDF page rendered with PyMuPDF and visually inspected."}
    if args.record_reviewed:
        review.write_text(json.dumps(rec, indent=2) + "\n")
    if not review.exists():
        raise SystemExit("record a visual review first (--record-reviewed)")
    saved = json.loads(review.read_text())
    if saved["report_pdf_sha256"] != rec["report_pdf_sha256"] or saved["pitch_pdf_sha256"] != rec["pitch_pdf_sha256"]:
        raise SystemExit("PDFs changed since the recorded visual review")

    SUB.mkdir(exist_ok=True)
    shutil.copy2(rpdf, SUB / f"{NAME}.pdf")
    shutil.copy2(rtex, SUB / f"{NAME}.tex")
    shutil.copy2(rpdf.parent / "pitch/Investor_Presentation.pdf", SUB / f"{PITCH_NAME}.pdf")
    shutil.copy2(ptex, SUB / f"{PITCH_NAME}.tex")
    assets = []
    for source, target, pattern in (
        (REP / "figures", SUB / "report_assets/figures", "*.pdf"),
        (ptex.parent / "figures", SUB / "figures", "*.pdf"),
        (ptex.parent / "generated", SUB / "generated", "*.tex"),
    ):
        target.mkdir(parents=True, exist_ok=True)
        for asset in sorted(source.glob(pattern)):
            assets.append(Path(shutil.copy2(asset, target / asset.name)))
    shutil.copy2(REP / "number_map.csv", SUB / "number_map.csv")
    summary = {"report_pages": len(rp.pages), "pitch_slides": len(pp.pages), "checks": checks,
               "visual_review": saved,
               "numerical_review": "Frozen D2 headline results, retrospective subperiod figures and D5 portfolio-context figures checked against the compiled PDFs. See research/D3_D4_review/review.md and research/D5_review/ for the independent reconstructions.",
               "final_report_pdf_sha256": sha(rpdf), "final_pitch_pdf_sha256": sha(ppdf)}
    (SUB / "verification_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")

    # ---- research_project.zip (written only here)
    root = C.PROJECT
    skip = lambda p: any(x in {"__pycache__", ".DS_Store"} for x in p.parts) or p.suffix in {".log", ".aux", ".pyc"}
    members = []
    for d in ("src", "research"):
        members += [p for p in (root / d).rglob("*") if p.is_file() and not skip(p)]
    for name in RESULT_DIRS:
        result_dir = C.RES / name
        assert result_dir.is_dir(), f"Missing result directory: {result_dir}"
        members += [p for p in result_dir.rglob("*") if p.is_file() and not skip(p)]
    members += [root / "SPEC.md", root / "PROGRESS.md", root / "requirements.txt"]
    wb = root / "project.data.xlsx"
    wb_included = wb.stat().st_size < 25 * 1024 * 1024
    if wb_included:
        members.append(wb)
    members += [REP / "template.tex", REP / "main.tex", REP / "pitch/Investor_Presentation.tex",
                REP / "pitch/Presenter_Notes.template.md", REP / "pitch/Presenter_Notes.md", REP / "number_map.csv",
                REP / "visual_review.json", rpdf, ppdf]
    members += sorted((REP / "figures").glob("*.pdf")) + sorted((REP / "pitch/figures").glob("*.pdf")) + sorted((REP / "pitch/generated").glob("*.tex"))
    members.extend(assets)
    for name in (NAME, PITCH_NAME):
        members.extend([SUB / f"{name}.pdf", SUB / f"{name}.tex"])
    members.extend([SUB / "number_map.csv", SUB / "verification_summary.json"])
    members = sorted({m.resolve() for m in members})
    wb_sha = sha(wb)
    assert wb_sha == "0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e"
    readme = render_readme(wb_sha, wb_included)
    assert "{{WORKBOOK_" not in readme and "{{RESULTS_" not in readme
    (SUB / "README_RUN.md").write_text(readme)
    manifest = {"files": {m.relative_to(root).as_posix(): sha(m) for m in members}}
    manifest["files"]["README_RUN.md"] = hashlib.sha256(readme.encode()).hexdigest()
    zpath = SUB / "research_project.zip"
    from zipfile import ZIP_DEFLATED, ZipFile
    with ZipFile(zpath, "w", compression=ZIP_DEFLATED, compresslevel=8) as z:
        for m in members:
            z.write(m, Path("project") / m.relative_to(root))
        z.writestr("project/README_RUN.md", readme)
        z.writestr("project/research_manifest.json", json.dumps(manifest, indent=2) + "\n")
    with ZipFile(zpath) as z:
        assert z.testzip() is None
        names = z.namelist()
        assert len(names) == len(set(names))
        assert all(n.startswith("project/") and ".." not in Path(n).parts for n in names)
        assert not any("__pycache__" in n or n.endswith((".log", ".aux")) for n in names)
        for rel, d in manifest["files"].items():
            member = "project/" + rel if rel != "README_RUN.md" else "project/README_RUN.md"
            assert hashlib.sha256(z.read(member)).hexdigest() == d, rel
        for required in ("project/src/diagnostics/d5_context.py", "project/results/D5_context/NOTES.md",
                         "project/results/D5_context/blends_monthly.csv", "project/research/D5_review/frozen_hashes_before.txt"):
            assert required in names, required
        nmem = len(names)
    manifest["zip"] = {"bytes": zpath.stat().st_size, "members": nmem, "sha256": sha(zpath),
                       "workbook_included": wb_included, "workbook_sha256": wb_sha}
    (SUB / "research_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (SUB / "CONTENTS.md").write_text(f"""# Final project submission

Upload the following three files together.

- `{NAME}.pdf` is the {len(rp.pages)}-page research report.
- `{PITCH_NAME}.pdf` is the {len(pp.pages)}-slide institutional presentation.
- `research_project.zip` contains the workbook, research, code, results, dependencies and both documents ({zpath.stat().st_size / 1e6:.2f} MB, {nmem} members). Start with `project/README_RUN.md` after extraction.

The remaining files are local copies for inspection. Both TeX files compile from this directory with Tectonic. Keep `report_assets/` for the report and `figures/` and `generated/` for the pitch. The number map links displayed figures to their inputs. The manifest records SHA-256 digests and the verification summary records the build checks.
""")
    print(f"Packaged: report {len(rp.pages)} pages, pitch {len(pp.pages)} slides, zip {zpath.stat().st_size} bytes, {nmem} members, workbook included: {wb_included}.")


if __name__ == "__main__":
    main()
