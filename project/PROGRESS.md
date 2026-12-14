# FINCB9339 final project progress

[Specification](SPEC.md) · [Final review](research/Q8_review.md)

**Current edition, December 14, 2026.** The 15-page technical report and 20-slide pitch supersede earlier editions. The entries below preserve the research timeline. The latest review appears at the end. For execution use the packaged README_RUN.md.

## Session handoff (written 2026-12-13, late evening)

**Deadline: Monday 2026-12-14, 5pm EST** (project.pdf p. 1).

**Stage.** We are in the pre-submission QA stage, which follows the user's brief of 2026-12-13 (§1–§11). SPEC "Pre-submission QA stage" holds the task definitions and the constraints. Resume with `/coordinate project/ resume the pre-submission QA stage from PROGRESS.md`.

**Standing user instructions for this stage:**
- **Models.** Researcher opus/medium, developer sonnet/medium, reviewer opus/medium, reporter sonnet/medium.
- **Builds.** Compile and package in scratch outside OneDrive (for example /private/tmp), then copy the outputs back. In-place builds hit OneDrive file locks.
- **Checkpoint.** When D3 and D4 are verified, STOP and report the robustness and diagnostic findings to the user before Q5/Q6. The user decides the framing if a result materially weakens P2. They do: see D4.
- **Priority if time runs short.** Q7 A–B, then D3, D4, Q5, Q6, Q7 C, Q8. Drop lower-priority items rather than cutting verification of higher ones.
- **Outside-assistance disclosure.** This is the user's decision. Flag it and draft options; do not resolve it. project.pdf p. 5 allows outside help if it is disclosed with full contact information. Whether AI assistance must be disclosed is unresolved.
- **package.py string checks.** package.py asserts "H-b(1) is not supported", "H-b(2) is supported" and the slide title "The ask: a staged pilot mandate". When internal identifiers are removed from the narrative, update these checks to match.
- **No external actions.** Do not commit, push or submit anything externally.

**State of each task when the session ended.** Background agents do not survive the session. Treat every task marked "in progress" or "in review" below as interrupted, and check its outputs on disk before relaunching.

| Task | State | What exists on disk | Next action |
| --- | --- | --- | --- |
| D3 sensitivity | done; independent review D3-R was running | `results/D3_sensitivity/` complete; `src/robustness/sensitivity.py` | Re-run the review D3-R (opus/medium, read-only). The prompt was: protocol compliance, baseline reproduction, independent recompute of the β/h 63, cap 0.35, daily and biweekly variants, the cap-binding mechanics, and NOTES descriptive only. Partial reviewer scratch in /private/tmp/d34r/ is not trusted. |
| D4 retro diagnostics | done; independent review D4-R was running | `results/D4_retro/` complete; `src/diagnostics/d4_retro.py` | Re-run the review D4-R in the same dispatch: independent recompute of the claims, subperiods, leg attribution and concentration; no engine rerun on held-out; labelling. |
| R5 rationale memo | researcher was running; **no output yet** | `research/R5_rationale.md` does NOT exist | Relaunch R5 with the same scope (SPEC R5). Section 7b, the retrospective evidence, can now use the D4 numbers. |
| Q7 A/C repro and portability | **done** (developer report; not independently reviewed) | New: `requirements.txt` (pinned, Python 3.12.14); `src/repro/compare_results.py` (exits 1 on FAIL, tol 1e-10, ignores timestamps and the SPEC hash); `src/report/README_RUN.template.md` (Setup, Path A rebuild from archive, Path B reproduce in a fresh work tree then compare). Changed: `src/report/package.py` (renders the README from the template), `common.py` (`set_results_root`), `build_report.py` and `build_pitch_assets.py` (`--results-root`; default output byte-identical). Clean-extraction test: Path A builds byte-identical; Path B order S1→D1→D1b→D1c→D2→D2x (about 1 min total), all compare PASS at max diff 0. Repo `results/`: 118 files hash-identical before and after. | For Q7 B, package.py must add `requirements.txt` and `results/D1/`, the full `D1b/` and the full `D1c/` (about 28 MB uncompressed) so that compare covers them. Note that tectonic PDFs rebuilt in scratch are about half the size of the current ones (font or metadata); check this at regeneration. Q8 reviews Q7. |
| Checkpoint report to user | not yet given | — | After D3-R and D4-R pass, report to the user (headlines below) and wait for the framing decision. |
| Q5 report revision / Q6 pitch revision | queued | current user-revised `report/`, `report/pitch/` | After the checkpoint. Revise; do not rebuild. Reporter sonnet/medium. |
| Q7 B package regeneration | queued | current `submission/` is STALE: the pitch PDF in the zip differs from the standalone copy | Regenerate everything last, after Q5/Q6, in scratch, then copy back and check hashes. |
| Q8 final adversarial review | queued | — | Opus/medium, on the final documents, code and zip. Critical and major findings go back to their owner, then are re-verified. |

**Checkpoint headlines (verified by the developers' own checks; independent review pending):**
- **D3 (design and validation, P2, one factor at a time):**
  - The f30 cap of 0.25 binds on 100% of design and validation days and refreshes, so the σ-window and vol-target variants are identical to baseline. Cap 0.15/0.35 rescales return, MDD and turnover, and leaves Sharpe at about 0.626 in design and −1.707 in validation.
  - Design Sharpe is positive for all 11 variants and validation Sharpe negative for all 11. The β/h window moves Sharpe most (design 0.533–0.626).
  - Refresh daily or biweekly changes Sharpe only slightly.
  - The gross cap never binds.
- **D4 (held-out, retrospective, descriptive):**
  - All three preliminary claims are confirmed: cap on 95.011% of days (1295/1363); ex-2020 return 4.7073%, vol 4.0656%, Sharpe 1.157832; 2022-01..2024-05 return 0.8106%, vol 3.6975%, Sharpe 0.219227.
  - Unconstrained |w_f30| = 0.10/σ has median 0.60 (2.4× the cap). Realized vol is 6.00% against the 10% target, and only 2020 exceeds it (10.98%).
  - 2020 is 56% of the summed held-out return, and the top 10 days, all in 2020, are 45% of it.
  - Post-2021 fade: the f90 leg went from +5.1%/yr (2019–21) to −14.1%/yr (2022–24-05). Against 2019+2021 only, the f30 premium fell about 10 pp.
  - **This materially weakens the P2 case.** P2 is a fixed-notional spread in practice, not vol-targeted, and its held-out strength is concentrated in 2020. The user decides the framing at the checkpoint.

**Other open user decisions:**
- the outside-assistance disclosure (draft options at the checkpoint);
- the pitch "ask": the user added a staged pilot mandate outside the workflow, and §6 asks for the mandate sizes and risk limits to be checked as illustrative and defensible.

**Out-of-workflow revision logged 2026-12-13.** After P1 was verified, the user revised outside the agent workflow:
- `report/` and `report/pitch/`: reading guide, sample-replication section, P4 section and Table A, literature list, staged ask, investor number formats, B&W report figures, refresh-skip wording fix;
- `src/report/*.py` and the packaging.

The prior version is archived at `_archive/pre_claude_revision_2026-12-13/`. P1's verified status applies to the archived version only. The current report and pitch have **not** been independently reviewed, so the final review (Q8) covers them in full. Revise these sections; do not rebuild them. Held-out run verified by independent reviewer (D2-R PASS C1–C7). Held-out is spent: no rule, parameter or code changes (H-a). H-f pitch test is NOT supported and must be disclosed. Earlier stage constraint (R1 only): specialists on opus/medium.

**P1 editorial revision.** The current package contains a 14-page report and a 19-slide pitch deck with a worked shock example and expanded index methodology. The deck embeds its charts and links to a final references slide. The report and pitch clarify the benchmark evidence, the timing test, the expiry diagnostics and the scope of the turnover-based cost estimates. The frozen results and workbook are unchanged. The review dates, slide count and archive hash in the P1 row below describe the original publication.

| ID | Owner | State | Depends on | Evidence or next action |
| --- | --- | --- | --- | --- |
| S1 | developer | verified | — | Verified by S2 2026-12-13. Run: `$HOME/.venvs/sys-inv/bin/python project/src/sample_replication.py`. Input SHA-256 `0dab7531…109e`. Next-row timing (w[t-1]·r[t]) matches workbook `sample_ret`, max diff 8.1e-17 over 2,868 rows (`results/S1/reconciliation.csv`). Headline: ann. 0.15064, vol 0.09838, Sharpe 1.53123, MDD −0.14940, turnover 66.8/yr. Optional polish (non-blocking): weight-implied reconstruction in `anomalies.csv`; note SPY_ret = 0 on 2012-10-31. |
| S2 | reviewer | verified | S1 | PASS C1–C6 2026-12-13 (opus/medium, read-only; scratch outside repo). Independent formula rebuild matches to 8.1e-17; metrics within 1e-5; rerun byte-identical except run timestamp. C5: 23/26 zero `f30w_ret` days are stale F-contract quotes; 3 (2018-02-13, 2019-04-17, 2020-06-17) unexplained, near F1 expiry. Strategy-data treatment open (see SPEC). |
| S3 | researcher | verified | S1 | Memo `research/S3_memo.md` delivered 2026-12-13; coordinator check against S3-a to S3-e passed. Scripts copied from scratch to `research/S3_code/` (hashes match memo §7). **Finding:** the sample is a VIX basis-carry trade hedged with SPY. sign(f30_alloc) = −sign(f30−VIX) on 100% of held rows. Ex-ante R²: f30 0.85/0.90, SPY 0.63/0.72 (linear/tree, validation). Ex-post t+1..t+5 never beats ex-ante; no t+1 spike. **No evidence of look-ahead** (strong for held sign and size, moderate for blank days). Unexplained: the blank rule (hints of hysteresis) and a 2/9 SPY/f30 ratio floor. Descriptive only; no independent review. |
| R1 | researcher | verified | — | Memo `research/R1_memo.md` (opus/medium; no backtests, checked by coordinator). User approved 2026-12-13 with changes; frozen as SPEC "Approved strategy" (P0–P2, A1–A4, T1–T4, DT1–DT4, E1–E4, X1–X2). |
| D1 | developer | verified | S2, R1 | Verified 2026-12-13 by user decision, as the implementation of the ORIGINAL frozen rule. Basis: developer self-checks 23/23 and a coordinator spot-check. **No independent reviewer pass was run.** Run: `$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1.py`. `results/D1/` is the frozen record and must not be changed. Finding: the f30-only band plus the cap froze the hedge legs (`results/D1/band_cap_diagnostics.csv`), which led to amendment D1b. |
| D1b | developer | verified | D1 | Reviewer PASS C1–C8 on 2026-12-13 (opus/medium, read-only, independent re-implementation in the scratchpad). Run: `$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1b.py` → `results/D1b/`. Estimates, P&L, metrics and attribution match within 5e-11 to 8e-9. Schedule: 626 week-ends, 482 refreshes, 144 skips. Gate, held-out lock and `results/D1` reproduction confirmed. Write-up notes: (1) the DT4 published sensitivity equals the base case because both reconstructed days rebuild to exactly 0, so the 'basket moved' flag was a false positive; (2) NOTES lists 9 interpretations, not 7; (3) `results/` is untracked, so 'unchanged' rests on a rerun match. |
| R2 | researcher | verified | — | Memo `research/R2_memo.md`, checked by the coordinator against R2-a to R2-e. User approved 2026-12-13 with decisions (a)–(f) and added V4 (SPEC "R2 approved"). **Held-out signal look:** the θ_2020 fit used 2019 SPY data, and memo §4.2 shows Feb-2020 levels of VIX, RVhat, f30 and f60. Signal-only, no returns; must be disclosed in the P1 write-up. |
| D1c | developer | verified | D1b, R2 | Reviewer PASS C1–C6 and C8 on 2026-12-13 (independent GL kernels, refits, gates and simulator; all 7 portfolios reproduce to 1.2e-10; metrics to 9.3e-9). Verified for design-common and validation only. C7 FAIL concerns the held-out path, now in D2a. Write-up notes: (1) V4 is included on bias, not RMSE; (2) α2 sits at its bound of 6 for the 2009–15 refits, so the design kernels differ from later years; (3) the first delay-timing design row comes from a pre-RVhat decision; (4) validation forecast accuracy is kept as descriptive only; (5) `results/D1c/comparisons.csv` labels P4 vs P1 'primary', but under H-b it is secondary, and D2 reports it as secondary. |
| D2a | developer | verified | D1c | Reviewer PASS C1–C6, GO, 2026-12-13 (pre-2019 only). The bootstrap reproduces exactly on the same indices and within Monte Carlo error with an independent RNG; labels, H-f, equality with D1b/D1c and the held-out read-through are confirmed. Minor: (1) `config.json`/NOTES do not record the real outdir, so it is logged here; (2) a crash mid-run leaves the outdir non-empty and needs a disclosed rerun; (3) the nested-empty-outdir guard is loose, not relevant for `results/D2`. |
| D2 | coordinator | verified | D2a verified | **Single held-out run done 2026-12-13**, exit 0, all unit checks PASS, outdir `project/results/D2`, input hash unchanged. Command: `$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d2.py --window heldout --unlock-heldout --flagship P2 --outdir project/results/D2`. H-b(1) P1 vs matched-vol P0: ΔSharpe −0.14610, CI [−0.59496, 0.31294]. H-b(2) P2 vs P1: ΔSharpe +1.43826, CI [0.33960, 2.43125]. H-f: D = −0.40160, CI [−0.72248, −0.07340] → **not supported** (P1 improves under the delay). No changes allowed after the run (H-a). Reviewer D2-R PASS C1–C7 2026-12-13: independent engine matches all 1,363 held-out rows (≤5e-11), actions 100%; metrics ≤5.4e-9; bootstrap reproduces exactly, independent RNG within MC error; rerun byte-identical except run_log timestamps; 11 flagged held-out days all kept as published. C5 diagnosis: P1 delay gain comes from gate flicker (18 one-day closed spells = 83% of the base−delay gap; top 5 spells = 89%; SVB Mar-2023 cluster −0.04435); exits occur at local vol spikes and the next-day f30w_ret averages −2.43%. Feb–Mar 2020 contributes only −0.00513. Disclosures for write-up: α1 at upper bound 6.0 in the 2020 and 2023 refits (affects P4/V1/V2 in 2021, 2024); `results/D2/NOTES.md` line 11 carries smoke-template wording ("not run here") — disclosed, file not edited (H-a). X2 diagnostics moved to D2x. |
| D2x | developer | verified | D2 | Developer (sonnet) complete 2026-12-13. Run: `$HOME/.venvs/sys-inv/bin/python project/src/diagnostics/d2x.py` → `results/D2x/` (trend_by_state, expiry_by_bucket, vixnode_split, vixnode_by_bucket_P1, slope_artefact, checks, inputs_sha256, NOTES). Input hash `0dab7531…109e`. Self-checks: reconciliation ≤5.6e-17; derived gate matches held-out `gate_open_at_decision` 1363/1363, and w_f30==0 in design 2391/2391 and validation 503/503. Only allowed paths changed (coordinator check). Headlines: P1 gate closed on 49% of down-trend vs 8% of up-trend days (design), 27% vs 11% held-out; P2 return concentrates in the 0–2 day F1-expiry bucket (design 0.275 of 0.342; held-out 0.234 of 0.474); VIX-node days ≈9–10%; interpolated vs contract slope corr 0.92–0.94, gate disagreement 2.2–3.4% of days with small P1 P&L. Reviewer D2x-R (sonnet, light spot-check, read-only) 2026-12-13: PASS on trend (held-out P1, design P2), expiry (held-out P2 buckets 0–2 and 16+), slope artefact (held-out: 46/1363 disagreements, corr 0.9153) and output paths. NOTES PASS with notes: one wrong sentence on exits vs re-entries, corrected by the coordinator in NOTES.md line 11. Held-out VIX-node cells not spot-checked. Write-up caveat: the 'share of total' columns are unstable where window totals are near zero (e.g. held-out P1 down 895%). |
| R3 | coordinator | verified | D2 | Note `research/R3_note.md`; run `$HOME/.venvs/sys-inv/bin/python project/research/R3_code/r3.py` → `research/R3_code/out/`. Design (n=2,387, NW lag 4): corr(z,basis) −0.70, corr(z,slope) −0.72; ΔlogVIX₅ on z −0.0236 (t −5.19), robust in leave-one-year-out; P2₅ ΔR² +0.0039, z coef −0.00054 (t −1.33), sign flips without 2008 or the stress episodes. Reused holdout descriptive only. **No independent review** (user scoped it as coordinator-only). |
| P1 | reporter | verified | D2 | **Verified 2026-12-13.** Submission in `submission/`: `Project_Hanyu_Zhang_FINCB9339.pdf` (12 pp.) and `Project_Pitch_Hanyu_Zhang_FINCB9339.pdf` (18 slides), .tex copies, CONTENTS.md, number_map.csv (628 rows), research_manifest.json, verification_summary.json, `research_project.zip` (100 members incl. workbook; SHA-256 `b58dee59…29ba`). Build: `python project/src/report/build_report.py` → tectonic main.tex; `build_pitch_assets.py` → tectonic deck; `package.py` (full list in report Appendix A / README_RUN.md). Reviews: P1-R (opus) PASS with notes, 629/629 numbers, rebuild byte-identical; 1 moderate (S1 full-sample Sharpe vs Q4) + 10 minor + 3 rubric gaps fixed by reporter; P1-R2 (sonnet) recheck PASS with notes, all 14 items verified, 628 rows + every PDF decimal match, all 12 pages viewed. Final edit (unmeasured roll-timing sentence removed) checked by coordinator only: absent from PDF text, submission PDF = report PDF, zip intact and hash matches manifest. Residual rubric limitations (disclosed): no parameter grid (frozen spec, spent holdout); market implementation qualitative only; pitch terms slide is a placeholder (Q2). |

| Q-log | user | logged | P1 | Out-of-workflow revision of the report, pitch, `src/report/*.py` and packaging on 2026-12-13. Prior version: `_archive/pre_claude_revision_2026-12-13/`. Not reviewed; covered by Q8. |
| R5 | researcher | ready | — | Interrupted at session end with no output. Relaunch (opus/medium) → `research/R5_rationale.md`: economic rationale, citation audit and P4 math spec (SPEC R5). |
| D3 | developer | in review | D1b | Done 2026-12-13 (sonnet). Run `$HOME/.venvs/sys-inv/bin/python project/src/robustness/sensitivity.py` → `results/D3_sensitivity/` (PROTOCOL.md written first). Baseline = D1b P2 exactly in memory, file precision in CSV. Common dates design 2008-01-04..2016-12-30 (n 2265), validation 2017-01-03..2018-12-31 (n 503). f30 cap binds on 100% of design/validation days → σ-window and vol-target variants identical to baseline; cap rescales; design Sharpe >0 and validation <0 for all 11 variants. Protocol notes: 252-day β/h also sets warmup 252; biweekly odd week-end slots, skipped not shifted. Independent review D3-R interrupted at session end: re-run. |
| D4 | developer | in review | D2 | Done 2026-12-13 (sonnet). Run `$HOME/.venvs/sys-inv/bin/python project/src/diagnostics/d4_retro.py` → `results/D4_retro/` (retrospective, descriptive). Claims confirmed: cap on 95.011% of days (1295/1363); ex-2020 0.047073/0.040656/1.157832; 2022-01..2024-05 0.008106/0.036975/0.219227. Unconstrained |w_f30| median 0.60 (2.4× cap); realized vol 6.00% vs 10% target. 2020 = 56% of summed return; post-2021 fade driven by f90 hedge cost (~−14%/yr) and lower f30 premium. 13/14 checks pass; leg-sum residual 5.6e-11 vs 1e-12 (10-dp storage). Independent review D4-R interrupted at session end: re-run. |
| Q7 | developer | in progress | — | A/C done 2026-12-14 (see the handoff table): requirements.txt, src/repro/compare_results.py, README_RUN.template.md, --results-root in the build scripts; the clean-extraction test passed and results/ is unchanged. B (regenerate the package, add requirements.txt and results/D1, D1b, D1c to the zip) runs last, after Q5/Q6. Not independently reviewed; Q8 covers it. |
| Q5 | reporter | queued | R5, D3, D4, checkpoint | Revise the technical report. |
| Q6 | reporter | queued | D3, D4, checkpoint | Refine the pitch. |
| Q8 | reviewer | queued | Q5, Q6, Q7 | Final adversarial review (opus/medium), then verify the corrections. |

States are `queued`, `ready`, `in progress`, `in review`, `verified`, and `blocked`. The coordinator records evidence paths and the next action here when state changes. For a blocker, record the unmet dependency or the failed check and its evidence.

## 2026-12-14 recovery • coordinator • supersedes earlier task states

- Recovery verified by git status, directory/timestamp inventory, assignment and source inspection, diff of pitch sources, shasum -a 256 project/project.data.xlsx (0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e). Project untracked. Preserve external revision and separate submission title edit. Prior QA applies to its recorded hashes only.
- D3-R/D4-R in review, one read-only reviewer, prior scratch /tmp/d34r. Independently reconstruct pre-2019 variants and reconcile archived D2 only, derive precision bounds. R5 researcher in progress using recovered Claude agent a61d48dda0454dbd2. Q7A/C developer in review against /tmp/q7 and fresh scratch checks. No held-out rerun, archived output edits or retuning. Shared interpreter verified. Q5/Q6 blocked on Section 13 user decision, Q7B/Q8 queued. Coordinator persists reviews.

### Recovery audit and corrections • coordinator • in review

ZIP integrity and 109 manifest entries pass via zipfile and SHA-256, 110 members including manifest. Missing on disk README_RUN.md is generated. Report 16 pp hash prefix 10b61faa1bdc agrees across versions. Pitch 19 slides, standalone 788db0c7b8d1 vs zip/report bac66ab4574b, title at line 49. ZIP predates SPEC, ledger, four reporting scripts, D3/D4 and Q7. Preserve template.tex → main.tex and Investor_Presentation.tex with newer submission title merged only after approval. Historical 12-page/18-slide P1 review does not cover these.
Reviewer flagged full-sheet D3 read, D4 input leakage beyond permitted files, reversed inequality, weight terminology, inconsistent top-N denominators. Original sources and D4 outputs saved in _archive/pre_checkpoint_2026-12-14/. Ran shared python on scratch copies of src/robustness/sensitivity.py and src/diagnostics/d4_retro.py in /tmp/qa9339.J2PHoL/project. Bounded 3021-row D3 read, diff -qr all CSV/config identical, only timestamps differ in log. D4 D2-only 9/9, 208 observable risk windows, precision bound 5e-11 per term plus product and FP allowance, corrected notes and CSVs. Next independent recheck.

### Section 13 checkpoint • D3-R and D4-R verified • 2026-12-14

Independent reviewer confirmed corrected files. Reproduce from project/ with the shared interpreter on research/D3_D4_review/check3.py then check4.py. See sibling review.md. Protocol write in prior agent a60590ae8abcebcfb record 35 (04:56:27 UTC) preceded script/run record 40 (04:57:00). D1b daily max error <5.001e-11, metrics <5e-9. 30,448 common-date daily observations across 11 variants match within 5.1e-13. Both sigma windows and 12% target invariant, 8% target changes 14 design days. All validation Sharpes negative. D4 effective cap 1295/1363, refresh 207/218, estimated uncapped daily scale exceeds cap 1171/1237. Derived median k 0.60758 on 208 refreshes. Daily residual 5.60879e-11 within per-row rounding allowance. D4 descriptive only. Workbook and 99 original files in S1/D1/D1b/D1c/D2/D2x matched prior /tmp/q7/results_hash_before.txt.
Q7A/C coordinator reran src/repro/compare_results.py --archive project/results/<stage> --repro <scratch>/project/results/<stage> (default 1e-10), D1/D1b/D1c 19/22/19 files from /tmp/q7/repro, D3/D4 5/9 from /tmp/qa9339.J2PHoL, maximum difference zero. D4 comparison checks transfer only. See research/Q7_review.md and research/R5_rationale.md for intermediate status. No new held-out execution or fresh dependency installation.
Blocked pending user choice of investment framing, mandate terms and disclosure. After approval finish outstanding R5 and Q7A/C checks, Q5 reconcile Appendix A and new evidence, Q6 preserve newer title and agree risk language, Q7B scratch package plus hashes, Q8 independent academic, visual, numerical and extraction review.

R5 researcher delivered research/R5_rationale.md at checkpoint, status in review. Ten references identified, Eraker–Wu title correction and claim qualifications flagged, P4 specification recorded. Q7A/C in review, updated comparator evidence appended to research/Q7_review.md. Reconfirm external installation, negative tests, build roots, interpreter behavior and ZIP during approved follow-up. Checkpoint decisions pending. No disclosure inserted.

## Approved final revision • December 14, 2026

Q5 and Q6 in progress under separate reporters, Q7A/C developer in progress, Q7B coordinator preparing checks, Q8 queued for independent review. User approved exposure-capped relative value with institutional diversification application, conditional $1m pilot and potential $10m expansion, agreed loss budget and independent review. No change to portfolio rules or frozen results. Shared interpreter verified. Course syllabus and project handout reviewed. CBS requires written AI permission, which remains unconfirmed. Draft held separately for the author's decision.

The author confirmed permission and requested no further policy checks. Use the approved Option 1 wording in the technical report only. The separate working draft was archived.

### Q6 in review • Q7B in progress

Revised 20-slide Investor_Presentation.tex, Presenter_Notes.template.md and build_pitch_assets.py. Shared Python build_pitch_assets.py and Tectonic --keep-logs compiled in scratch without warnings. Inspected slides, reconciled annualized vs summed contributions, verified the title, conditional ask and signed late attribution. package.py now includes TeX assets for both documents, numerical provenance and source checks. Main report and independent review pending.

### Q5/Q6 in review • Q7A/C verified within tested scope • Q8 ready

Shared Python build_report.py followed by build_pitch_assets.py, Tectonic --keep-logs for both and PyMuPDF rendering in /tmp/final9339.iAkpvO. Inspected all 15 pages and 20 slides. Corrected split Figure 4 caption, disclosure pagination, annual contribution units and unused benchmark turnover macro. Report template, presentation and respective builders contain approved framing, economics, forecast math, D3/D4, mandate and disclosure in report. Q7_review.md records 88/88 comparisons at zero numeric difference, 24 fixture cases, actual refusal checks, alternate roots and installed dependency validation. External installation and fresh held-out execution untested. Q7B and Q8 require archive extraction, independent review and any fixes before delivery.

### Final independent review • Q5, Q6, Q8 verified • Q7B release checks

The independent AI reviewer checked all pages, slides, code, workbook sample, one held-out sizing example, metrics and D3/D4 against the assignment. No critical or major findings. Corrected short-cover direction, benchmark h=0 and SPY sizing, and validation units. Reviewer confirmed revised pages 2 and 9. All other report pages and slides are render-identical. Evidence in research/Q8_review.md. Q7 README alternate-root procedure now creates the results parent and stages absent directories. Tested from an empty working copy, matching the combined map.

Release checks use the shared interpreter with src/report/package.py --record-reviewed in scratch after both builds and visual review. The first clean extraction rebuilt both canonical and both submission TeX sources with identical page renderings, and both independent D3/D4 scripts passed. Final transfer is gated on repeating these checks with the revised files and matching individual and ZIP SHA-256 digests. The manifest holds the archive digest outside the ZIP. No held-out rerun or strategy change.

### Q7B final transfer • verified • 2026-12-14

Coordinator transferred the release built in /tmp/final9339.iAkpvO into the repo. All sources, research, results, SPEC.md and builders were SHA-256-identical between scratch and the repo before the copy, and none was edited after packaging. A clean-extraction rebuild from the zip in scratch (Path A) produced byte-identical main.tex, number maps, generated tables and notes, and page renders identical across all 15 pages and 20 slides. Path C D3/D2x/D4 compare PASS 21/21 at max diff 0. Results check against /tmp/q7/results_hash_before.txt 118/118 OK, D2 19/19. src/strategy, workbook and D2 unchanged since the 12-13 package. The stale report/pitch outputs and main.aux/main.out moved to _archive/pre_final_2026-12-14/report/. The stale submission was already archived there byte-identical. Every repo file now equals scratch, except report/OUTLINE.md (P1 planning memo) and ignored __pycache__. testzip clean, 219 members, embedded PDFs equal standalone. Reviewer Q7B-R (opus/medium, read-only) PASS: headline and 20+ further numbers per document match results/D2, no blocking issues.
- research_project.zip 4ab77809c7c4424e91c15c84c17a8df93bd002299b447c1bd76d84e0f1d6bf1e
- Project_Hanyu_Zhang_FINCB9339.pdf (15 pp) 6d0a679ca8b9275a51421f94f22f528461942acc7c0cb26e64551c6f997eb169
- Project_Pitch_Hanyu_Zhang_FINCB9339.pdf (20 slides) 91955a9a0fd813240d13d3f4db8a402d365542f9caba33c19d1890ee11558aec
- research_manifest.json 7255560b46dcebb6662b99e62140349f619d300f3e1ebcae87c1fa01c61d7981
Nothing committed or submitted.

## D5 portfolio context and conditions • 2026-12-14 01:10 EST • in progress

Baseline is the post-wording package: report 6d0a679c…, pitch 01918ba5…, zip deee8268…. The user's pitch-wording pass at 00:52, archived in _archive/pre_pitch_wording_2026-12-14/, was not in the Q7B entry above. Backup in _archive/pre_D5_2026-12-14/ (report/, submission/, src/report/, SPEC.md, PROGRESS.md). Frozen hashes in research/D5_review/frozen_hashes_before.txt (166 files). Spec is SPEC "D5", with cutoffs fixed before data inspection. D5a/b developer in progress. Then reviewer, then reporter. Target verified by 13:00 EST.

### D5a/D5b done • D5-R and D5-W in progress • 01:25 EST

- src/diagnostics/d5_context.py writes results/D5_context/. It is deterministic, and 49/49 checks pass.
- The SPEC.md snapshot mismatch came from the D5 spec being appended 26 s after the hash snapshot. SPEC.md was dropped from frozen_hashes_before.txt (now 165 files), and the pre-D5 SPEC is an exact byte prefix. See research/D5_review/SPEC_note.md.
- 20% monthly blend vs SPY:
  - Lower max DD, worst month, CVaR and downside beta in all windows.
  - Sharpe higher in design, held-out (+0.12557 [0.04772, 0.19078]) and full. Lower in validation (−0.19431 [−0.35884, −0.05601]).
- Blend shallower than SPY in 7/7 stress episodes.
- P2 earned in VIX > 25, f90/f30 backwardation and high VVIX. It bled when VIX < 15 and VVIX was below its expanding median.
- Running in parallel: independent reviewer D5-R (read-only) and reporter D5-W (sources in repo, builds in scratch). Nothing is packaged into the repo before D5-R passes.

### D5-R verified • 2026-12-14

- An independent reviewer recomputed every D5 output from raw inputs with separate code (research/D5_review/check_d5.py, review.md):
  - Largest difference 4.99e-11 against the 1e-9 threshold.
  - Bootstrap CIs exact.
  - 4,257 stitched rows with 0 label mismatches.
  - Truncation and perturbation test on 25 dates: 0 mismatches. A full-sample median would change 712 labels.
  - Frozen check 165/165 OK, and the SPEC prefix is intact.
- Two minor wording points, non-blocking. The stress-table blend keeps its drifted intra-month weights. The COVID leg result should not be generalised. Both were passed to the reporter for the documents. NOTES.md is left as generated.
- D5a/D5b verified. D5-W in progress.

### D5-W verified • D5 packaged into repo • 2026-12-14

- **Changes.** Reporter D5-W edited template.tex, Investor_Presentation.tex, Presenter_Notes.template.md and five src/report builders.
  - Report §10 is now "Why P2 is interesting: portfolio context and conditions", with Tables 7–9 and a when-it-works/fails paragraph.
  - The page-1 summary leads with D5 and keeps the caveats, including the validation Sharpe drag.
  - New pitch slides 3–4.
  - package.py gains D5 and page-limit checks, and the zip now includes D5_context, d5_context.py and D5_review.
- **Frozen list narrowed.** The coordinator dropped src/report/* (authorized builders) and results/D2a_smoke/ (not packaged, not frozen) from research/D5_review/frozen_hashes_before.txt, now 141 files (see SPEC_note.md). It then reran d5_context.py: data CSVs and NOTES.md were byte-identical, and only checks, inputs_sha and run_log changed. The README §C D5 note was reworded.
- **Checks.**
  - Repackaged in /private/tmp/d5build.CDQg with --record-reviewed.
  - Clean extraction: generated TeX and maps byte-identical, all 17 pages and 22 slides render-identical, and d5_context.py passes 49/49 in the archive with identical outputs.
  - The coordinator inspected report pp. 1 and 13–15 and pitch s3–4, plus a contact sheet of all 22 slides.
  - In the repo: report/ and submission/ byte-identical to scratch, testzip clean, embedded PDFs equal to standalone.
  - Frozen 141/141 OK, results baseline 118/118 OK, SPEC prefix intact.
- **Engine.** The pitch is now built with Tectonic rather than the user's pdfTeX build, and all slides were inspected.
- **Backups.** _archive/pre_D5_2026-12-14/.
- **Hashes.**
  - Project_Hanyu_Zhang_FINCB9339.pdf (17 pp) 270c59d02a0a4d252e05507af8d3ab5b896e778540b5c3126deb3e03e0790207
  - Project_Pitch_Hanyu_Zhang_FINCB9339.pdf (22 slides) 9b2a2fb93ab2c91f7229a6f402f92e3ef937a9084bebcbacd9208395bee22438
  - research_project.zip (242 members) 07caf422480d7fc414b65c608293c6e2bb905f09b8e0374796e499e7ea7e9920
- Nothing committed or submitted.

### Page-13 wording fix • 2026-12-14

- At the user's request, one clause in report/template.tex §10 was changed: "which is the convexity an investor would want, but not in design" became "a favourable asymmetry in that window only; it did not hold in design".
- The report was rebuilt in /private/tmp/d5build.CDQg. Only page 13 changed in rendering. Pages 1 and 13 were inspected.
- package.py --record-reviewed passed. testzip is clean (242 members), and the embedded PDFs equal the standalone copies. Frozen check 141/141 OK. The pitch is unchanged.
- Backup in _archive/pre_clause_2026-12-14/.
- Hashes:
  - report 4968a9784427fc745b5e8325c4208916f86f99e272a616311f5dc1d07ef23b4c
  - pitch 9b2a2fb93ab2c91f7229a6f402f92e3ef937a9084bebcbacd9208395bee22438
  - zip faf14603a4e7332d1e1c6dee97c4fa4b4c82c025b31ad16d2f3d02c1e7c358c6
