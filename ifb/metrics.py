"""Scores predictions against labels: confusion matrix, precision/recall, per-scenario detection."""
from collections import Counter, defaultdict


def _div(a: int, b: int) -> float | None:
    return round(a / b, 4) if b else None


def score(cases: list[dict], predictions: list[dict]) -> dict:
    preds = {p["case_id"]: p for p in predictions}
    missing = [c["case_id"] for c in cases if c["case_id"] not in preds]
    if missing:
        raise ValueError(f"{len(missing)} cases have no prediction, e.g. {missing[0]}")
    tp = tn = fp = fn = 0
    per = defaultdict(Counter)
    for c in cases:
        label, p = c["label"], preds[c["case_id"]]
        expected, flagged = label["should_flag"], bool(p["flag"])
        tp += expected and flagged
        tn += not expected and not flagged
        fp += not expected and flagged
        fn += expected and not flagged
        s = per[label["scenario"]]
        s["n"] += 1
        s["flagged"] += flagged
        if label["expected_finding"]:
            s["explained"] += label["expected_finding"] in p.get("findings", [])
    precision, recall = _div(tp, tp + fp), _div(tp, tp + fn)
    return {
        "n": len(cases), "TP": tp, "TN": tn, "FP": fp, "FN": fn,
        "accuracy": _div(tp + tn, len(cases)), "precision": precision, "recall": recall,
        "f1": round(2 * precision * recall / (precision + recall), 4) if precision and recall else None,
        "false_positive_rate": _div(fp, fp + tn),
        "per_scenario": {k: dict(v) for k, v in sorted(per.items())},
    }


def to_markdown(title: str, r: dict) -> str:
    rows = ["n", "TP", "TN", "FP", "FN", "accuracy", "precision", "recall", "f1", "false_positive_rate"]
    out = [f"# {title}", "", "| Metric | Value |", "|---|---|", *[f"| {k} | {r[k]} |" for k in rows], "",
           "| Scenario | n | flagged | correct finding |", "|---|---|---|---|"]
    for s, c in r["per_scenario"].items():
        out.append(f"| {s} | {c.get('n', 0)} | {c.get('flagged', 0)} | {c.get('explained', '—')} |")
    return "\n".join(out) + "\n"
