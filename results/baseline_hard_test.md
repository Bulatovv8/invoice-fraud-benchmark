# Rule baseline — hard test (seed 505, 1000 cases)

| Metric | Value |
|---|---|
| n | 1000 |
| TP | 490 |
| TN | 278 |
| FP | 184 |
| FN | 48 |
| accuracy | 0.768 |
| precision | 0.727 |
| recall | 0.9108 |
| f1 | 0.8086 |
| false_positive_rate | 0.3983 |

| Scenario | n | flagged | correct finding |
|---|---|---|---|
| amount_anomaly | 52 | 52 | 52 |
| arithmetic_error | 45 | 45 | 45 |
| benign_reminder | 60 | 60 | — |
| bin_invalid | 26 | 26 | 26 |
| bin_mismatch | 42 | 42 | 42 |
| duplicate_invoice | 31 | 31 | 31 |
| duplicate_probable | 45 | 45 | 45 |
| iban_changed | 56 | 56 | 56 |
| iban_changed_same_bank | 35 | 35 | 35 |
| insufficient_data | 30 | 30 | 30 |
| large_legit_order | 53 | 53 | — |
| legit_iban_change | 30 | 0 | — |
| low_quality | 34 | 34 | 34 |
| new_supplier | 44 | 44 | 44 |
| normal | 248 | 0 | — |
| recurring_delivery | 71 | 71 | — |
| subtle_amount_anomaly | 48 | 0 | 0 |
| suspicious_message | 50 | 50 | 50 |
