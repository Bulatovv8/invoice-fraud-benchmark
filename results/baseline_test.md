# Rule baseline — standard test (seed 303, 1000 cases)

| Metric | Value |
|---|---|
| n | 1000 |
| TP | 560 |
| TN | 440 |
| FP | 0 |
| FN | 0 |
| accuracy | 1.0 |
| precision | 1.0 |
| recall | 1.0 |
| f1 | 1.0 |
| false_positive_rate | 0.0 |

| Scenario | n | flagged | correct finding |
|---|---|---|---|
| amount_anomaly | 69 | 69 | 69 |
| arithmetic_error | 63 | 63 | 63 |
| bin_invalid | 33 | 33 | 33 |
| bin_mismatch | 45 | 45 | 45 |
| duplicate_invoice | 40 | 40 | 40 |
| duplicate_probable | 68 | 68 | 68 |
| iban_changed | 60 | 60 | 60 |
| insufficient_data | 43 | 43 | 43 |
| legit_iban_change | 40 | 0 | — |
| low_quality | 33 | 33 | 33 |
| new_supplier | 57 | 57 | 55 |
| normal | 400 | 0 | — |
| suspicious_message | 49 | 49 | 49 |
