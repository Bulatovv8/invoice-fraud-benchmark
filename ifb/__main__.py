"""CLI:
  python -m ifb generate --split test --out data/test
  python -m ifb baseline data/test --out predictions.jsonl
  python -m ifb evaluate data/test predictions.jsonl [--markdown results.md]
"""
import argparse
import json
import sys
from pathlib import Path

from ifb import baseline, generator, metrics


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ifb", description="Invoice Fraud Benchmark")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate a split")
    g.add_argument("--split", choices=generator.SPLITS, default="test")
    g.add_argument("--seed", type=int)
    g.add_argument("--n", type=int)
    g.add_argument("--out", type=Path, required=True)
    b = sub.add_parser("baseline", help="run the rule-based baseline")
    b.add_argument("data", type=Path)
    b.add_argument("--out", type=Path, required=True)
    e = sub.add_parser("evaluate", help="score predictions")
    e.add_argument("data", type=Path)
    e.add_argument("predictions", type=Path)
    e.add_argument("--markdown", type=Path)
    a = ap.parse_args(argv)

    if a.cmd == "generate":
        seed, n, weights = generator.SPLITS[a.split]
        worlds, cases = generator.generate(a.n or n, a.seed if a.seed is not None else seed, weights=weights)
        a.out.mkdir(parents=True, exist_ok=True)
        _write_jsonl(a.out / "worlds.jsonl", worlds)
        _write_jsonl(a.out / "cases.jsonl", cases)
        print(f"{len(cases)} cases in {len(worlds)} worlds -> {a.out}")
    elif a.cmd == "baseline":
        preds = baseline.predict(_read_jsonl(a.data / "cases.jsonl"), _read_jsonl(a.data / "worlds.jsonl"))
        _write_jsonl(a.out, preds)
        print(f"{len(preds)} predictions -> {a.out}")
    else:
        r = metrics.score(_read_jsonl(a.data / "cases.jsonl"), _read_jsonl(a.predictions))
        print(json.dumps({k: v for k, v in r.items() if k != "per_scenario"}, indent=2))
        if a.markdown:
            a.markdown.write_text(metrics.to_markdown(f"Results on {a.data}", r), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
