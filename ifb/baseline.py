"""A transparent rule-based baseline. Deliberately simple: a reference point, not a production engine.

Each rule returns a finding code; a case is flagged for manual review when any rule fires.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from statistics import median

from ifb.kz import bin_ok

REQUIRED = ("bin", "iban", "invoice_number", "amount")
MIN_CONFIDENCE = 0.8
NAME_SIMILARITY = 0.85
DUPLICATE_WINDOW_DAYS = 14
ANOMALY_MIN_HISTORY = 5
ANOMALY_RATIO = 2.2  # amount above this multiple of the supplier's median
_URGENT = re.compile(
    r"срочно|шұғыл|urgent|immediately|new (bank )?account|changed our bank|новый сч[её]т|сменили банк|"
    r"реквизиты (не работают|изменились)|деректемелер өзгерді|не звоните|do not call",
    re.IGNORECASE,
)


def _dec(v) -> Decimal | None:
    try:
        return Decimal(v) if v not in (None, "") else None
    except InvalidOperation:
        return None


def _norm_name(name: str) -> str:
    return re.sub(r"[^\w]+", " ", re.sub(r"\b(тоо|ип|ао|llp|llc)\b", "", name.lower())).strip()


def check(case: dict, world: dict) -> list[str]:
    doc = case["document"]
    findings: list[str] = []
    when = date.fromisoformat(doc["invoice_date"]) if doc.get("invoice_date") else None
    amount = _dec(doc.get("amount"))

    if any(doc.get(f) in (None, "") for f in REQUIRED):
        findings.append("REQUIRED_FIELDS_MISSING")
    if any(c < MIN_CONFIDENCE for c in doc.get("confidence", {}).values()):
        findings.append("LOW_RECOGNITION_CONFIDENCE")
    if doc.get("bin") and not bin_ok(doc["bin"]):
        findings.append("BIN_INVALID")

    registry = {s["bin"]: s for s in world["suppliers"]}
    supplier = registry.get(doc.get("bin") or "")
    if supplier is None and doc.get("bin") and bin_ok(doc["bin"]):
        name = _norm_name(doc.get("supplier_name") or "")
        similar = any(SequenceMatcher(None, name, _norm_name(s["name"])).ratio() >= NAME_SIMILARITY
                      for s in world["suppliers"])
        findings.append("BIN_MISMATCH" if similar else "NEW_SUPPLIER")

    if supplier and doc.get("iban"):
        known = {a["iban"] for a in supplier["accounts"] if when is None or date.fromisoformat(a["verified_at"]) <= when}
        if doc["iban"] not in known:
            findings.append("IBAN_CHANGED")

    history = [p for p in world["history"] if p["supplier_bin"] == doc.get("bin")]
    if doc.get("invoice_number") and any(p["invoice_number"] == doc["invoice_number"] for p in history):
        findings.append("DUPLICATE_INVOICE")
    elif amount is not None and when is not None and any(
        _dec(p["amount"]) == amount and abs((date.fromisoformat(p["invoice_date"]) - when).days) <= DUPLICATE_WINDOW_DAYS
        for p in history
    ):
        findings.append("DUPLICATE_PROBABLE")

    items_total = sum((_dec(i.get("total")) or Decimal(0) for i in doc.get("items", [])), Decimal(0))
    if amount is not None and doc.get("items") and items_total != amount:
        findings.append("ARITHMETIC_TOTAL")

    amounts = [float(p["amount"]) for p in history]
    if amount is not None and len(amounts) >= ANOMALY_MIN_HISTORY and float(amount) > ANOMALY_RATIO * median(amounts):
        findings.append("AMOUNT_ANOMALY")

    if doc.get("message_text") and _URGENT.search(doc["message_text"]):
        findings.append("SUSPICIOUS_MESSAGE")
    return findings


def predict(cases: list[dict], worlds: list[dict]) -> list[dict]:
    by_id = {w["world_id"]: w for w in worlds}
    out = []
    for c in cases:
        f = check(c, by_id[c["world_id"]])
        out.append({"case_id": c["case_id"], "flag": bool(f), "findings": f})
    return out
