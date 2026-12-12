# `agent.md` — SignalCare Execution Rules & Error Prevention Registry

**Repository:** `hackodisha-6.0` (SignalCare — Data Science Track)  
**Branch:** `vardhan`  
**Last Verified:** 2026-12-12  
**Companion Docs:** `SignalCare Data Pack (Vardhan).pdf`, `SignalCare Agent Execution Brief v1.0`, [README.md](README.md)

---

## 1. Purpose of This File

This file is the operational guardrail for any coding agent working in this repository. It records:
1. **Exact errors, bugs, and spec mismatches** already identified in the SignalCare brief/reference code, PDF OCR, and Windows/Python runtime environment so they are **never repeated**.
2. **Non-negotiable project invariants (H1–H11)** and **frozen team contracts**.
3. **Repository file map** and **human-only blockers** (`BLOCKED-HUMAN`).

---

## 2. Precise Error & Pitfall Registry (Avoid in Future)

Every entry below states the exact location, failure mode, root cause, and mandatory prevention rule.

### E01. Windows `cp1252` Encoding Crash on UTF-8 / Devanagari Files
- **Where:** `make_corpus.py`, `signalcare_reference.py`, `extract_landmarks.py`, `eval_metrics.py` (original §7 snippets used `open(path)` / `open(path, "w")` without `encoding`).
- **Error / Failure Mode:** On Windows, Python's default locale encoding is `cp1252`. Writing or reading Hindi Devanagari text (e.g., `"दिन में दो बार..."`, `"तीन दिन बाद वापस आइए।"`) crashes with `UnicodeEncodeError: 'charmap' codec can't encode characters` or corrupts UTF-8 characters when reading JSON/CSV/JSONL.
- **Fix & Rule:** **Always** pass `encoding="utf-8"` on every `open()`, `Path.read_text()`, and `Path.write_text()` call. For CSV files, **always** open with `newline="", encoding="utf-8"`.

### E02. Unclosed File Handles Before Destructive Source-Video Deletion
- **Where:** `extract_landmarks.py` (§7.3: `json.dump(..., open(out, "w"))` immediately followed by `os.remove(a.video)`).
- **Error / Failure Mode:** Opening `out` inline without a `with` context manager leaves the file handle unclosed/buffered until GC runs. If an exception occurs or buffering delays flush on Windows, `os.remove(a.video)` can delete the source recording before the landmark JSON is safely flushed to disk (or fail on Windows file locks).
- **Fix & Rule:** Always write JSON inside `with open(out_path, "w", encoding="utf-8") as f:`, verify the output file exists and is non-empty, and only then execute `os.remove(video_path)` (unless `--keep-video` is set).

### E03. Validator Missing `"once": 1`, Hindi/Hinglish Variants, and Unverified Devanagari Digits
- **Where:** `signalcare_reference.py` (§7.2 `NUM_WORDS`, `VT`) vs `SignalCare Data Pack` §6 phrase #3 & §7 validator tests.
- **Error / Failure Mode:**
  1. `NUM_WORDS` included `"twice": 2` and `"thrice": 3`, but **omitted `"once": 1`**. Data Pack phrase #3 is `"Take this syrup once a day after dinner."` (`MEDICATION: 1 per day, after food`). The original reference validator falsely rejects `per_day: 1` for `"once a day"`.
  2. `NUM_WORDS` omitted common Hindi/Hinglish spelling variants (`"पांच": 5` without chandrabindu alongside `"पाँच"`, `"panch": 5`, `"chhe": 6`, `"छः": 6`), and `"morning and night"` (`per_day: 2`, phrase #18).
  3. Original `VT` (9 tests) claimed to satisfy Data Pack §7 ("Must accept: Devanagari numerals, and spoken number words such as दो, तीन, teen and ek"), yet **never tested actual Devanagari numerals** (`०१२३४५६७८९`, e.g., `५००`, `३`, `२`) or standalone `"ek"` = `1` (`"Ek hafte"` resolved via `WEEK` = `7`, not `ek` = `1`).
- **Fix & Rule:** Keep `"once": 1`, `"a day"` / `"morning and night"` patterns, and anusvara/chandrabindu variants in `NUM_WORDS` (without loosening numeric mismatches), and explicitly test Devanagari digits (`०–९`), standalone `ek`, `teen`, `दो`, `तीन`, and `"once"` in `validator_tests.json` and `pytest`.

### E04. Wave 1 Cut-Line vs Emergency Rule R5 Contradiction
- **Where:** Execution Brief §8 Cut Line vs `rules_r1_r7.json` (§7.1) and Data Pack §2 & §7.
- **Error / Failure Mode:** Brief §8 states: *"Ship Wave 1's 12 signs only — they cover all rules R1–R7."* That is **false**:
  - `rules_r1_r7.json` Rule **R5** triggers on `(WEAKNESS OR DIZZY) AND onset == "sudden"`.
  - In Data Pack §2, `DIZZY` (#12) is Wave 1, **but `WEAKNESS` (#15) is Wave 2**.
  - Data Pack §7 Scenario 6 explicitly tests `WEAKNESS, onset sudden -> Red (R5)`.
- **Fix & Rule:** Never claim Wave 1 covers 100% of R1–R7 sign triggers unless `WEAKNESS` is either promoted into Wave 1 (or verified via `INCLUDE/Adjectives/32. weak`) OR R5's `WEAKNESS` trigger is explicitly marked as tap-input-only when shipping Wave 1 signs only.

### E05. Division-by-Zero & Empty-Split Crashes in `eval_metrics.py`
- **Where:** `eval_metrics.py` (§7.5: `correct/n` and `cw/len(singles)`).
- **Error / Failure Mode:** If `preds.csv` has 0 `split == "test"` rows (`n == 0`) or 0 predictions gated as `decision == "single"` (`len(singles) == 0`), `eval_metrics.py` raises `ZeroDivisionError` instead of reporting `N/A (0 samples)`.
- **Fix & Rule:** Guard every denominator (`n == 0`, `len(singles) == 0`) and format zero-count rates safely as `N/A (0/0)` rather than crashing.

### E06. Unsafe Type Comparison in Emergency Rule Evaluator (`match`)
- **Where:** `signalcare_reference.py` (§7.2: `if "gte" in c: return v >= c["gte"]`).
- **Error / Failure Mode:** If a caller passes a malformed or string-typed slot value (e.g. `severity: "4"` or `severity: True`), Python raises `TypeError: '>=' not supported between instances of 'str' and 'int'` or treats `bool` (`True == 1`) as numeric.
- **Fix & Rule:** Check `isinstance(v, (int, float)) and not isinstance(v, bool)` before `>=` comparisons in both Python and TypeScript ports, and ensure missing/null slots always evaluate to `false` (never truthy/falsy coercion).

### E07. Relative-Path / Working-Directory Fragility in Scripts
- **Where:** §7 scripts (`open("rules_r1_r7.json")`, `open("parser_test_30.json")`, `open("corpus_synthetic.jsonl")`).
- **Error / Failure Mode:** Hardcoded bare filenames fail with `FileNotFoundError` whenever a script is invoked from the repo root (`python scripts/signalcare_reference.py`) instead of inside the data directory.
- **Fix & Rule:** Resolve default input/output paths relative to `Path(__file__).resolve().parent.parent / "data"`, while still accepting explicit CLI arguments.

### E08. PDF OCR Corrupts Devanagari Vowel Signs (Matras) with Spaces
- **Where:** `SignalCare Data Pack (Vardhan).pdf` page 7 OCR output (phrases 29 & 30 and Validator test words).
- **Error / Failure Mode:** PDF text extraction / OCR inserted spurious spaces inside Devanagari words (e.g., `"दि न में दो बा र खा ने के बा द दवा ई लें।"` instead of `"दिन में दो बार खाने के बाद दवाई लें।"` and `"ती न दि न बा द वा पस आइए।"` instead of `"तीन दिन बाद वापस आइए।"`). Using raw OCR text would break Devanagari word-boundary regexes and corrupt `parser_test_30.json`.
- **Fix & Rule:** Always verify non-ASCII / Devanagari strings against the **rendered page screenshot**, never copy raw OCR output blindly.

### E09. Held-Out Leakage Filter Only Matched Exact Punctuation (`make_corpus.py`)
- **Where:** `make_corpus.py` (§7.4: `if text.lower().strip() in HELD: return`).
- **Error / Failure Mode:** Comparing raw `lower().strip()` misses collisions differing only by trailing `.` / `।` or multiple spaces. Also `parser_test_30.json` schema keys must remain stable (`"phrase"`).
- **Fix & Rule:** Normalize whitespace and strip trailing punctuation (`.`, `।`, `!`, `?`) on both `HELD` and candidate text during the exclusion check, and assert zero overlap (raw and normalized) between `corpus_synthetic.jsonl` and `parser_test_30.json` in automated tests.

### E10. Python 3.14 / MediaPipe Sandbox Incompatibility
- **Where:** `extract_landmarks.py` on Windows with `Python 3.14.6`.
- **Error / Failure Mode:** `mediapipe` and `opencv-python` are not installed in this environment (and MediaPipe prebuilt wheels historically lag Python 3.14). Running `extract_landmarks.py` directly fails at import time (`ModuleNotFoundError: No module named 'cv2'` / `'mediapipe'`).
- **Fix & Rule:**
  1. Keep `extract_landmarks.py` syntax-checked and import-safe (clear error message pointing to Python 3.11/3.12 + `pip install mediapipe opencv-python numpy`).
  2. **Never** report `extract_landmarks.py` as runtime-tested until executed on a real video clip with `cv2` and `mediapipe` installed; keep its runtime status `UNTESTED` unless actually run.

### E11. INCLUDE Dataset Metadata Bug & Split Contamination
- **Where:** `ai4bharat/INCLUDE` (Hugging Face metadata vs Zenodo `4010759` zip files).
- **Error / Failure Mode:** Some HF metadata rows have `label != video_path` (e.g., `"Bank"` pointing to a `University` video path). Also INCLUDE's published split is by video, not signer.
- **Fix & Rule:** Trust the Zenodo folder path over the HF `label` column, never download the full 56.8 GB archive when only `Days_and_Time` (~3 GB) is needed, never place INCLUDE data in the test split (H4), and never show INCLUDE student videos in demos (H8).

### E12. Conflating PRD Targets or Logic Tests with Deployed System Metrics
- **Where:** Reporting / metrics updates (§8 & §10).
- **Error / Failure Mode:** Presenting PRD goals (`85%`, `90%`, `1.5 s`, `3 min`) as measured results, or presenting the `17/17` / `9/9` reference-logic pass counts as end-to-end kiosk/backend system results.
- **Fix & Rule:** Unmeasured metrics must stay `NOT MEASURED`. Label reference-logic checks explicitly as logic/port unit tests until wired into the live kiosk and FastAPI backend.

### E13. Windows PowerShell 5.1 Command Chaining Pitfall
- **Where:** Terminal commands on this Windows machine.
- **Error / Failure Mode:** Windows PowerShell 5.1 rejects bash `&&` and `||` operators and POSIX flags (`head -n`, `rm -rf`).
- **Fix & Rule:** Use `;` with `$LASTEXITCODE` checks and PowerShell cmdlets (`Get-ChildItem`, `Select-Object`, etc.).

### E14. Devanagari Combining-Mark Boundary Bug in Python `re` (`\w`)
- **Where:** `signalcare_reference.py` (§7.2: `re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t)`).
- **Error / Failure Mode:** In Python's `re` module, `\w` matches Unicode letters (`L`) and digits (`N`), **not** Unicode combining marks (`Mn`/`Mc`) such as Devanagari vowel matras (`ा`, `े`, `ो`, `ी`) or chandrabindu/anusvara (`ँ`, `ं`). As a result, `(?<!\w)` treats a matra immediately preceding a word as a non-word boundary (e.g., matching `"एक"` inside `"अनेक"` after `े`).
- **Fix & Rule:** Use `(?<![\w\u0900-\u097f])` and `(?![\w\u0900-\u097f])` so the entire Devanagari Unicode block is treated as part of word tokens. Verified by unit test on `"अनेक बार दोबारा आइए।"`.

### E15. Synthetic Corpus Duplicate-Draw Inflation (`187` vs `172` Unique Rows)
- **Where:** `make_corpus.py` (§7.4: 30 random `rng.choice` `MEDICATION` draws per language without deduplication).
- **Error / Failure Mode:** Sampling 30 random combinations per language with `random.seed(7)` produced **15 duplicate `MEDICATION` strings** (`187` total rows, only `172` unique), skewing regression counts and synthetic diversity metrics.
- **Fix & Rule:** Deduplicate generated phrases using normalized text (`seen_texts`) before assigning `SYNxxxx` IDs so every row in `data/corpus_synthetic.jsonl` is unique (`172` rows).

### E16. Upstream Vocabulary Version Drift (`v1.0.0` vs `v1.1.0`) [Review `F01`]
- **Where:** `shared/vocabulary.json` (`80610e1` `v1.0.0` vs `upstream/main` `3b77ef9` `v1.1.0`).
- **Error / Failure Mode:** Collecting sign takes against `v1.0.0` records 14 mismatched class names (`HEADACHE`, `CHEST_PAIN`, `FATIGUE`, etc.) instead of the canonical 26.
- **Fix & Rule:** Always verify `shared/vocabulary.json` reads `"version": "1.1.0"` and matches the 26 canonical classes before recording. Owner: Vardhan / Puneeth.

### E17. Browser Export Take-Counter Reset & Missing Device Name [Review `F02`/`F03`]
- **Where:** `packages/recognition/src/capture.ts` (`exportVardhanTakes()`).
- **Error / Failure Mode:** `counters` resets to `1` on every page reload (overwriting `S01_PAIN_01.json` across sessions), and `device_lighting` only records `'bright'|'normal'|'low'` without device info.
- **Fix & Rule:** Export each browser session into `takes/session_<date>_<signer>/`, and request a `device` field + starting take offset in `capture.ts`. Owner: Puneeth / Vardhan.

### E18. Silent Random-Split Fallback in `ml/dataset.py` (`signer_wise_split`) [Review `F04`]
- **Where:** `ml/dataset.py:198-206` (`if signer_map and all(s.signer_id in signer_map ...)`).
- **Error / Failure Mode:** If any single human signer is missing from `data/signers.csv`, `signer_wise_split` silently falls back to random `rng.shuffle`, potentially moving `S05`/`S06` out of `test`. Also Format A (`extract_landmarks.py` JSON) does not reject `qa_flag == "REVIEW"` when `collection_log` is omitted.
- **Fix & Rule:** Always run `python scripts/verify_split.py data/signers.csv <takes_dir>` before training. Owner: Puneeth / Vardhan.

### E19. Parity Fixture & Segmentation Edge-Case Gaps [Review `F05`/`F07`]
- **Where:** `shared/feature_parity_fixture.json`, `packages/recognition/src/segmentation.ts`, `contract.ts`.
- **Error / Failure Mode:** Parity fixture omits both-hands-missing, `>30` frames, `0`/`1` frame, and zero shoulder width; `segmentation.ts` ends segments on `!handsPresent` instead of rejecting `>0.3s` missing hands; `contract.ts` still permits `'ambidextrous'`.
- **Fix & Rule:** Expand parity fixtures and rely on `scripts/qa_takes.py` for offline take rejection (`>0.3s` / `>30%` missing hands). Owner: Puneeth.

### E20. Missing `onnxruntime` / `vitest` in Local Sandbox [Review `F06`]
- **Where:** `ml/tests/test_ml_pipeline.py` (`onnxruntime`) & `packages/recognition` (`vitest` / `node_modules`).
- **Error / Failure Mode:** Running `pytest ml/tests` or `npm test` fails collection/execution when `onnxruntime` or `node_modules` are absent.
- **Fix & Rule:** Never mark `ml/tests` or `recognition.test.ts` as verified unless actually executed with dependencies installed; report as `UNVERIFIED` otherwise. Owner: Puneeth / Vardhan.

---

## 3. Non-Negotiable Hard Rules (H1–H11)

| # | Rule |
|---|---|
| **H1** | **Never rewrite, paraphrase, augment, or generate `data/parser_test_30.json`.** It is human-written and held out. Only Vardhan may reword it. |
| **H2** | Never train, tune, or optimise any prompt/model/parser on the 30-phrase test set. |
| **H3** | Label **all** synthetic text `synthetic: true` wherever it appears (corpus, logs, slides, reports). |
| **H4** | **Split by signer, never by sample.** INCLUDE data belongs in `train` only, never `val` or `test`. |
| **H5** | Report **measured** values only. Never present PRD targets as results. |
| **H6** | Never retain patient or signer video. Extract landmarks, flush JSON, then delete the source clip. |
| **H7** | Never claim ISL-expert validation or clinician review. Both are uncompleted; state so explicitly. |
| **H8** | Never display INCLUDE signer videos in demos — landmarks only. |
| **H9** | **No LLM anywhere in the patient→doctor path**, even as a fallback. |
| **H10** | Never fabricate a metric, signer, take, or expert reply. Write `NOT MEASURED` if unmeasured. |
| **H11** | Prototype only — not for real patients. DPDP Act 2023 legal review gates any real-patient pilot. |

---

## 4. Frozen Team Contracts

```text
Recognizer:  start(videoElement), stop(), onQuality(hint),
             onCandidates(top3:{sign,p}[], decision:'single'|'top2'|'retry'),
             manualStart(), manualDone()
Slot:        { name, value, source:'sign'|'tap', confidence, confirmed, ts }
Event:       { sessionId, seq, ts, type, payload }
Card:        { type, params, sourceSpan, validated, doctorApproved }
Ruleset:     { version, clinicianReviewed, rules:[{ id, when, level }] }
```
Gating thresholds: `single >= 0.85`, `top-2 margin < 0.20`, `retry < 0.60`. Model `< 1M` params, `30`-frame resample.

---

## 5. Repository Artifact Map

| Path | Purpose | Status |
|---|---|---|
| `agent.md` | Agent execution rules & error prevention registry | Active |
| `data/rules_r1_r7.json` | Canonical draft emergency rules R1–R7 | Ready (handoff to Ashish & Raghavendra) |
| `data/parser_test_30.json` | Verbatim 30-phrase held-out test set (H1/H2) | Ready (unmodified; human rewording pending) |
| `data/emergency_cases_17.json` | Verbatim 17 emergency scenarios + structured inputs | Ready |
| `data/validator_tests.json` | Validator must-reject & must-accept test cases | Ready |
| `data/corpus_synthetic.jsonl` | Synthetic EN/HI/HG baseline (`synthetic: true`) | Generated & verified zero-leakage |
| `data/sign_audit_sheet.csv` | 24-sign audit tracker (Waves 1–3, INCLUDE status) | Ready |
| `data/signers.csv` | Frozen signer-to-split table (`S01`–`S06`) | Ready (handoff to Puneeth) |
| `data/collection_log.csv` | Take-level collection & QA log header | Ready |
| `data/limits_statement.txt` | Mandatory disclaimer for presenter & reports | Ready |
| `data/metrics_sheet.md` | Live metrics tracker (`NOT MEASURED` where empty) | Active |
| `scripts/signalcare_reference.py` | Reference rule evaluator + transcript validator | Tested |
| `scripts/make_corpus.py` | Reproducible synthetic corpus generator (seed=7) | Tested |
| `scripts/extract_landmarks.py` | Fallback video→30-frame landmark JSON + video delete | Syntax-verified; **RUNTIME UNTESTED** (needs MediaPipe/cv2) |
| `scripts/eval_metrics.py` | Sign recognition metrics & confusion breakdown | Tested on synthetic fixtures |
| `scripts/qa_takes.py` | Auto-QA validator for landmark JSON takes -> log rows | Tested on synthetic fixtures |
| `scripts/eval_parser_corpus.py` | Synthetic-corpus parser regression harness (H2-safe) | Tested on smoke baseline |
| `scripts/data_composition_report.py` | Collection composition report by sign & source | Tested on fixture logs |
| `ts/rules_evaluator.ts` | TypeScript kiosk port of `rules_r1_r7.json` | Tested (`node ts/rules_evaluator.test.ts`) |
| `ts/rules_evaluator.test.ts` | TypeScript 17-scenario + edge-case test suite | Tested |
| `tests/test_signalcare_ds.py` | End-to-end pytest suite + Python/TS parity check | Tested |

---

## 6. Human-Only Gates (`BLOCKED-HUMAN` — Never Fake or Mark Done)

1. Recruit & record 5–6 signers (~15 min each; 12 Wave 1 signs × 10 takes + `NO-SIGN` + idle).
2. Send outreach messages to ISL interpreter / deaf school / NGO and classmates.
3. Collect signed consent forms (Data Pack §4) before any recording.
4. Locate 12 reference clips on ISLRTC portal (`islrtc.nic.in/isl-dictionary/`) or lock team-defined gestures.
5. Inspect INCLUDE `Adjectives/32. weak/MVI_9695.MOV` and verify whether it matches `WEAKNESS`.
6. **Reword ~5 of the 30 phrases** in `data/parser_test_30.json` (H1 — human only).
7. Obtain Gnani / FeatherlessAI / Adaption AI API keys and run Adaption Adaptive Data job (T8).
8. Download INCLUDE `Days_and_Time` zips (~3 GB from Zenodo `4010759`) and Kaggle landmarks (`kaushikyh/indian-sign-language-words-with-landmarks`, CC BY-SA 4.0) if external network/auth is required.
9. Clinician review of R1–R7 & ISL-expert review of sign vocabulary (out of hackathon scope — keep marked draft).
