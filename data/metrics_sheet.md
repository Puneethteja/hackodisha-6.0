# SignalCare Metrics Sheet

**Status:** Prototype (unvalidated by ISL experts or clinicians)  
**Last Updated:** 2026-12-12  
**Rule (H5 / H10):** Record measured values only. PRD targets are goals, never results. Write `NOT MEASURED` where no real run exists.

| Metric | How Measured | Set | PRD Target | Measured |
|---|---|---|---|---|
| Unseen-signer top-1 accuracy | Test signers only | Sign test set | 85% | `NOT MEASURED` — 0 real takes collected (synthetic-only pipeline verified) |
| Per-class accuracy and confusion matrix | Test signers only | Sign test set | Report all | `NOT MEASURED` |
| Confident-wrong rate | Accepted as single candidate (`>= 0.85`) but wrong | Sign test set | Report | `NOT MEASURED` |
| Candidate shown, retry and top-2 rates | Gating counts | Sign test set | Report | `NOT MEASURED` |
| Sign end to candidate shown | Stopwatch or log on tablet | Demo run | 1.5 s | `NOT MEASURED` (hardware spikes `spike1.html`/`spike2.html` pending human run) |
| Parser accuracy | Cards matching expected | 30 phrases (`data/parser_test_30.json`) | 90% | `NOT MEASURED` — Ashish's parser not yet built |
| Validator rejection of bad cards | Rejected over total | Validator tests (`data/validator_tests.json`) | 100% | **12/12 (100%) on Python reference impl** (4/4 must-reject, 8/8 must-accept) — backend wiring pending (T4) |
| Emergency flags | Alerts matching expected | 17 scenarios (`data/emergency_cases_17.json`) | 100% | **17/17 (100%) on Python reference & TypeScript kiosk port** (identical outputs) — live kiosk/backend integration pending |
| Patient correction rate | Crosses over total confirmations | Test sessions | Report | `NOT MEASURED` |
| Intake completion time | Stopwatch | Test sessions | 3 min | `NOT MEASURED` |
| Slots complete in final report | Complete over total | Test sessions | 90% | `NOT MEASURED` |
| Data composition | Takes per source tag and per sign | `data/collection_log.csv` | Report | `0 takes collected` (`6` signers configured in `data/signers.csv`; INCLUDE deferred, `TODAY`/`YESTERDAY` out of scope, `UNKNOWN` via self-collection) |

> **Important Disclosure:** The two 100% results above validate rule/validator logic and Python↔TypeScript evaluator parity only — not end-to-end deployed system behavior. Sign vocabulary is not yet validated by ISL experts, and emergency rules R1–R7 are draft and not reviewed by clinicians. INCLUDE full download is deferred; `TODAY`/`YESTERDAY` are out of hackathon scope (Wave 3 cut); `UNKNOWN` will be self-collected. Cite Sridhar et al. (ACM MM 2020) only if INCLUDE-derived data is actually used.
