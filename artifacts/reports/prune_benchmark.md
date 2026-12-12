# SignalCare Prune Track Benchmark

| Variant | Params | Size (KB) | Load Time (ms) | Inference Mean (ms) | Inference P95 (ms) | Unseen-Signer Top-1 | Unseen-Signer Top-3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_fp32 | 350,138 | 1364.37 | 2.675 | 0.241 | 0.445 | 100.00% | 100.00% |
| pruned_fp32 | 98,282 | 384.03 | 1.511 | 0.098 | 0.162 | 100.00% | 100.00% |
| pruned_int8 | 98,282 | 112.51 | 5.802 | 0.105 | 0.112 | 100.00% | 100.00% |

> **Note:** Accuracy figures above were measured on synthetic held-out signers for pipeline verification only, not real ISL clinical signers.
