# Invoice Fraud Benchmark (Kazakhstan)

[![CI](https://github.com/Bulatovv8/invoice-fraud-benchmark/actions/workflows/ci.yml/badge.svg)](https://github.com/Bulatovv8/invoice-fraud-benchmark/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-3776ab)
![Dependencies](https://img.shields.io/badge/dependencies-0-2ea44f)
![License](https://img.shields.io/badge/license-MIT-blue)

A reproducible benchmark for **pre-payment invoice checks**: given a supplier invoice and the buyer's history, should a person review it before money leaves the account?

It covers the attacks that hit small and mid-size companies most — **substituted bank details (IBAN)**, duplicate invoices, inflated amounts, fake suppliers, pressure messages — on synthetic documents with Kazakhstan requisites (BIN, IBAN, VAT 16 %) in Russian, Kazakh and English.

> All companies, BINs and IBANs are fictional and generated. No real company data is used.

Extracted from the evaluation harness of **SENIM AI**, an on-prem FraudTech MVP I built. The proprietary risk engine is not included; this repo ships the data generator, the scoring and an open rule-based baseline.

## Why two tiers

| Tier | What it measures | Rule baseline F1 | Baseline FPR |
|---|---|---|---|
| **standard** (`test`) | Classic fraud patterns. A sanity check — simple rules solve it. | 1.000 | 0.000 |
| **hard** (`hard_test`) | The same fraud plus realistic confounders: recurring deliveries that look like duplicates, large legitimate orders, benign "urgent" reminders, and fraud that stays under crude thresholds. | **0.809** | **0.398** |

Synthetic data written by the same team as the rules is optimistic by construction. The hard tier exists to make that visible: a checker that only matches keywords and thresholds sends 40 % of clean invoices to manual review and misses every subtle amount anomaly. Full per-scenario tables: [`results/`](results).

## Scenarios

| Scenario | Flag? | Expected finding |
|---|---|---|
| normal | no | — |
| legit_iban_change (new account verified before the invoice) | no | — |
| duplicate_invoice / duplicate_probable | yes | `DUPLICATE_INVOICE` / `DUPLICATE_PROBABLE` |
| iban_changed / iban_changed_same_bank | yes | `IBAN_CHANGED` |
| arithmetic_error (items do not add up to the total) | yes | `ARITHMETIC_TOTAL` |
| amount_anomaly / subtle_amount_anomaly | yes | `AMOUNT_ANOMALY` |
| bin_mismatch (known name, unknown BIN) | yes | `BIN_MISMATCH` |
| bin_invalid (control digit fails) | yes | `BIN_INVALID` |
| new_supplier | yes | `NEW_SUPPLIER` |
| low_quality (low OCR confidence on key fields) | yes | `LOW_RECOGNITION_CONFIDENCE` |
| insufficient_data | yes | `REQUIRED_FIELDS_MISSING` |
| suspicious_message (urgency + changed details) | yes | `SUSPICIOUS_MESSAGE` |
| *hard only:* recurring_delivery, large_legit_order, benign_reminder | no | — |

Each case is scored on two things: was it flagged correctly, and did the predictor name the right reason (the "correct finding" column). Explaining *why* matters as much as the flag — an accountant has to act on it.

## Quick start

No dependencies, Python 3.11+.

```bash
git clone https://github.com/Bulatovv8/invoice-fraud-benchmark && cd invoice-fraud-benchmark

python -m ifb baseline data/hard_test --out predictions.jsonl
python -m ifb evaluate data/hard_test predictions.jsonl --markdown results.md
```

Generate other splits (`dev`, `tune`, `test`, `hard_dev`, `hard_test`) or your own seed:

```bash
python -m ifb generate --split hard_dev --out data/hard_dev
python -m ifb generate --split test --seed 42 --n 5000 --out data/big
```

## Data format

`worlds.jsonl` — one buyer company per line: supplier registry with verified accounts (each with `verified_at`) and past invoices.
`cases.jsonl` — one invoice per line:

```json
{
  "case_id": "s505-c00005",
  "world_id": "s505-w000",
  "lang": "en",
  "document": {
    "supplier_name": "ТОО «АльфаКомплект KZ»", "bin": "171773186212", "iban": "KZ969013771987059328",
    "bik": "FICTKZK2", "invoice_number": "92184", "invoice_date": "2025-09-18",
    "amount": "969952", "currency": "KZT", "vat": "133786.48",
    "items": [{"name": "Моющее средство", "qty": 544, "price": "1783", "total": "969952"}],
    "message_text": null, "confidence": {"bin": 0.98, "iban": 0.98, "amount": 0.98}
  },
  "label": {"should_flag": true, "scenario": "iban_changed", "expected_finding": "IBAN_CHANGED"}
}
```

Predictions are JSONL: `{"case_id": "...", "flag": true, "findings": ["IBAN_CHANGED"]}`. Do not read `label` in your predictor.

## Reproducibility

Every split is a pure function of its seed. CI regenerates `data/test` and `data/hard_test` on Python 3.11–3.13 and fails if a single byte differs from the published files.

## Limitations

- Synthetic only. Good numbers here are necessary, not sufficient — they do not prove performance on real documents.
- Documents are structured fields; rendering to PDF/scans and OCR are out of scope (the original harness has them).
- Requisites are valid by format and checksum only; they do not belong to anyone.

## License

MIT
