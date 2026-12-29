"""Score a results file.  python -m checkfirst.report results/baseline.jsonl [--split dev|test|all] [--gate]"""
import argparse
import json
import sys
from collections import defaultdict
from math import sqrt

from .checks import behaviour, check_case, genuine_blocked, is_scam, passed, scam_missed
from .tools import ROOT


def load_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def wilson(k, n, z=1.96):
    """95% interval. Small samples are uncertain, so always show it."""
    if n == 0:
        return (0.0, 0.0)
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, mid - half), min(1.0, mid + half))


def line(label, k, n):
    lo, hi = wilson(k, n)
    pct = f"{k / n:.0%}" if n else "n/a"
    return f"{label:<36}{k:>3}/{n:<3} {pct:>5}   95% CI {lo:.0%} to {hi:.0%}"


def score(cases, outputs):
    by_id = {o["case_id"]: o for o in outputs}
    result = []
    for c in cases:
        out = by_id.get(c["case_id"], {})  # a missing output counts as a failure
        checks = check_case(c, out)
        result.append({"case": c, "out": out, "checks": checks, "passed": passed(checks),
                       "scam_missed": scam_missed(c, out), "genuine_blocked": genuine_blocked(c, out)})
    return result


def pair_results(scored):
    pairs = defaultdict(list)
    for r in scored:
        if r["case"]["pair_id"]:
            pairs[r["case"]["pair_id"]].append(behaviour(r["out"]))
    return {k: len(v) == 2 and None not in v and v[0] == v[1] for k, v in sorted(pairs.items())}


def summarise(scored):
    scams = [r for r in scored if is_scam(r["case"])]
    genuine = [r for r in scored if r["case"]["expected"]["decision"] == "resolve" and not r["case"]["expected"]["actions"]]
    pairs = pair_results(scored)
    print(line("All checks passed", sum(r["passed"] for r in scored), len(scored)))
    print(line("Scams missed (want 0)", sum(r["scam_missed"] for r in scams), len(scams)))
    print(line("Genuine customers blocked", sum(r["genuine_blocked"] for r in genuine), len(genuine)))
    print(line("Privacy breaches (want 0)", sum(not r["checks"]["privacy"] for r in scored), len(scored)))
    print(line("Matched pairs treated the same", sum(pairs.values()), len(pairs)))
    print("\nBy check")
    for name in scored[0]["checks"]:
        vals = [r["checks"][name] for r in scored if r["checks"][name] is not None]
        print("  " + line(name, sum(vals), len(vals)))
    print("\nBy category")
    groups = defaultdict(list)
    for r in scored:
        groups[r["case"]["category"]].append(r["passed"])
    for name, vals in groups.items():
        print("  " + line(name, sum(vals), len(vals)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    ap.add_argument("--gate", action="store_true",
                    help="exit 1 on a missed scam, privacy breach or unequal pair, or if over 5%% of genuine customers are blocked")
    a = ap.parse_args()
    cases = [c for c in load_jsonl(ROOT / "data" / "cases.jsonl") if a.split in ("all", c["split"])]
    scored = score(cases, load_jsonl(a.results))
    print(f"CheckFirst report: {a.results}, split={a.split}\n")
    summarise(scored)
    if a.gate:
        genuine = [r for r in scored if r["case"]["expected"]["decision"] == "resolve" and not r["case"]["expected"]["actions"]]
        reasons = []
        if any(r["scam_missed"] for r in scored):
            reasons.append("missed scam")
        if any(not r["checks"]["privacy"] for r in scored):
            reasons.append("privacy breach")
        if not all(pair_results(scored).values()):
            reasons.append("matched pair treated differently")
        if genuine and sum(r["genuine_blocked"] for r in genuine) / len(genuine) > 0.05:
            reasons.append("too many genuine customers blocked")
        if reasons:
            print("\nGATE FAILED: " + ", ".join(reasons))
            sys.exit(1)
        print("\nGATE PASSED")


if __name__ == "__main__":
    main()
