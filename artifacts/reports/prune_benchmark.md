# SignalCare Prune Track Benchmark

| Variant | Params | Size (KB) | Load Time (ms) | Inference Mean (ms) | Inference P95 (ms) | Unseen-Signer Top-1 | Unseen-Signer Top-3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_fp32 | 350,138 | 1364.37 | 3.157 | 0.285 | 0.475 | 100.00% | 100.00% |
| pruned_fp32 | 98,282 | 384.03 | 1.795 | 0.089 | 0.125 | 100.00% | 100.00% |
| pruned_int8 | 98,282 | 112.51 | 6.980 | 0.156 | 0.306 | 100.00% | 100.00% |

> **Note:** Accuracy figures above were measured on synthetic held-out signers for pipeline verification only, not real ISL clinical signers.
