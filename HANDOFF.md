# SignalCare — Data Science Handoff (`vardhan` branch)

**Owner:** Chinimilli Venkata Hema Vardhan (Data Scientist)  
**Last Updated:** 2026-12-12  
**Companion Docs:** [agent.md](agent.md), [REVIEW_UPSTREAM.md](REVIEW_UPSTREAM.md), [data/limits_statement.txt](data/limits_statement.txt)

---

## 1. Delivered & Verified Artifacts
- **Emergency Rules (`data/rules_r1_r7.json`, `data/emergency_cases_17.json`)**:
  - Python reference ([`scripts/signalcare_reference.py`](scripts/signalcare_reference.py)): **17/17 PASS**.
  - TypeScript kiosk port ([`ts/rules_evaluator.ts`](ts/rules_evaluator.ts), [`ts/rules_evaluator.test.ts`](ts/rules_evaluator.test.ts)): **17/17 PASS** (+ 3 edge-case guards, Python↔TS parity verified).
- **Transcript Validator (`data/validator_tests.json`, `scripts/signalcare_reference.py`)**: **12/12 PASS** (4/4 must-reject, 8/8 must-accept including Devanagari digits, `ek`, `teen`, `दो`, `तीन`, `once`).
- **Held-Out Parser Test Set (`data/parser_test_30.json`)**: Verbatim 30 phrases from Data Pack §6 (unmodified per **H1**; never train/tune on this per **H2**).
- **Synthetic Corpus (`data/corpus_synthetic.jsonl`, `scripts/make_corpus.py`)**: **172 unique synthetic phrases** across EN/HI/HG and 8 card types, all tagged `synthetic: true` (**H3**) with zero overlap against `parser_test_30.json`.
- **QA, Metrics & Split-Guard Scripts**:
  - [`scripts/qa_takes.py`](scripts/qa_takes.py) (take-level auto-QA -> `data/collection_log.csv`)
  - [`scripts/eval_metrics.py`](scripts/eval_metrics.py) (unseen-signer accuracy, confusion, confident-wrong, gating rates)
  - [`scripts/data_composition_report.py`](scripts/data_composition_report.py) (takes per sign & source tag)
  - [`scripts/eval_parser_corpus.py`](scripts/eval_parser_corpus.py) (synthetic-only parser regression harness)
  - [`scripts/verify_split.py`](scripts/verify_split.py) (pre-training guard for **H4** + **F04** unmapped-signer bug) — verified on mock takes: **5 mapped takes (`S01`, `S02`, `S05`) -> `SPLIT VERDICT: SAFE`**, **unmapped `S99` -> `SPLIT VERDICT: UNSAFE - DO NOT TRAIN`**.
  - [`scripts/extract_landmarks.py`](scripts/extract_landmarks.py) (fallback clip→landmarks + video delete; **RUNTIME UNTESTED** without `cv2`/`mediapipe`).
  - [`scripts/download_include_time.py`](scripts/download_include_time.py) (optional Zenodo `Days_and_Time` helper; **DEFERRED**).
- **Templates & Tracking**: `data/sign_audit_sheet.csv`, `data/signers.csv`, `data/collection_log.csv`, `data/metrics_sheet.md`, `data/limits_statement.txt`.

---

## 2. Phase 6 Verification Snapshot (All Run on `vardhan`)
- `python -m pytest -v ml/tests`: **9 passed in 15.36s** (with `onnxruntime 1.32.0`, `onnx 1.23.2`, `onnxscript 0.7.2` installed).
- `python -m pytest -v tests/`: **9 passed in 0.32s**.
- `python scripts/signalcare_reference.py`: **Emergency rules: 17/17**, **Validator: 12/12**.
- `packages/recognition`: `npm test` (Vitest) **8 passed (8)**; `npm run typecheck` **PASS**; `npm run build` **PASS**.
- **PR Creation (`gh` CLI not installed)**: Manual PR required at https://github.com/araj170805/hackodisha-6.0/compare/main...vardhan.

---

## 3. Dataset Scope & Collection Instructions
- **INCLUDE (`Days_and_Time` / full 56 GB) DEFERRED**: `TODAY` and `YESTERDAY` are Wave 3 (cut from hackathon scope). Partial download parked in `data/include_raw/` (gitignored, never committed).
- **Kaggle 51 MB landmarks (`kaushikyh/indian-sign-language-words-with-landmarks`, CC BY-SA 4.0)**: **SKIPPED** (requires Kaggle auth + unverified whether shoulders are intact in the 224×224 cropped frames for Puneeth's shoulder-center normalization). Self-collected `UNKNOWN` is sufficient.
- **Collection via `packages/recognition/capture.html`** (landmarks-only; zero video frames/blobs stored; confirm consent first):
  1. **Wave 1 (12 signs)**: `PAIN, HELP, CHEST, STOMACH, HEAD, BREATHLESS, FEVER, VOMIT, YES, NO, BLEEDING, DIZZY`.
  2. **`UNKNOWN` via self-collection**: Each signer records **10 random non-vocabulary gestures** via `capture.html` with `sign = UNKNOWN`, `source = "team imitation"` (6 signers = **60 takes**).
  3. **`NO-SIGN`**: Record **>= 60 takes** across signers (hands resting, adjusting hair, scratching, natural gestures).
  4. **Avoid take-counter overwrite (`F03`)**: Export each session into its own directory: `takes/session_<date>_<signer>/`.
  5. **Before training**, run QA and the split guard:
     ```powershell
     python scripts/qa_takes.py takes/session_<date>_<signer> --out-log data/collection_log.csv
     python scripts/verify_split.py data/signers.csv takes/session_<date>_<signer>
     ```

---

## 4. `BLOCKED-HUMAN` List (Never Fake)
- Record 5–6 signers (`0` real takes collected so far).
- Collect signed consent forms before any recording.
- Locate 12 ISLRTC reference clips (`islrtc.nic.in/isl-dictionary/`) or lock team-defined gestures.
- Reword ~5 of the 30 phrases in `data/parser_test_30.json` (**H1** — human only).
- Obtain Adaption AI / Gnani / Featherless API keys.
- Run hardware spikes (`spike1.html`, `spike2.html`) on target tablet/laptop.
- Open PR on GitHub: https://github.com/araj170805/hackodisha-6.0/compare/main...vardhan.

---

## 5. Open Questions for Puneeth (from `REVIEW_UPSTREAM.md` §9)
1. Confirm `upstream/main` (`3b77ef9`, `vocabulary.json` `v1.1.0`) is synced across all active branches before collection starts.
2. Can you add a `device` field (or `navigator.platform`) to `device_lighting` and a starting take offset in `exportVardhanTakes()` so reloads don't overwrite `*_01.json` (`F03`)?
3. Should `signer_wise_split` in `ml/dataset.py` raise `ValueError` instead of silently falling back to random splits when `signers_csv` is passed and an unmapped signer appears (`F04`)?
4. Confirm `softmax` is applied to ONNX `logits` before confidence gating everywhere (verified in `classifier.ts:151`; confirm Python eval/benchmark parity).
5. Confirm mirroring augmentation swaps left/right hand labels in addition to negating `x` (verified in `ml/augment.py:12-35`; confirm no edge cases in training).

---

## 6. Honesty & Limitations Note
- All current model accuracy figures (`artifacts/reports/train_metrics.json`, `prune_benchmark.md`) are **synthetic-only** (`is_synthetic_only: true`), not real ISL clinical signers.
- The 17/17 rules and 12/12 validator results validate reference logic and Python↔TS parity only, not deployed end-to-end integration.
- The sign vocabulary is **not** validated by ISL experts, and emergency rules R1–R7 are **draft** and **not** reviewed by clinicians.
- Cite INCLUDE (Sridhar et al., ACM MM 2020, CC-BY-4.0) **only if** INCLUDE-derived data is actually used in training.
- SignalCare is an unvalidated student prototype and must **never** be used with real patients.
