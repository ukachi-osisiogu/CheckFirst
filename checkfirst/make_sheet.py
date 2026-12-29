"""Fill a labelling sheet with an agent's answers.
python -m checkfirst.make_sheet results/my_agent.jsonl labels/my_labels.csv [--split dev]
"""
import argparse
import csv
import sys
from pathlib import Path

from .report import load_jsonl
from .tools import ROOT

COLS = ["case_id", "split", "category", "conversation", "agent_decision", "agent_actions", "agent_answer",
        "verdict_pass_fail", "first_failure", "failure_type", "severity_1_to_3", "notes", "labeller"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("sheet")
    ap.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    a = ap.parse_args()
    if Path(a.sheet).exists():
        sys.exit(f"{a.sheet} already exists. Choose a new name so labels are not overwritten.")
    outs = {o["case_id"]: o for o in load_jsonl(a.results)}
    n = 0
    with open(a.sheet, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLS, restval="")
        w.writeheader()
        for c in load_jsonl(ROOT / "data" / "cases.jsonl"):
            if a.split in ("all", c["split"]):
                o = outs.get(c["case_id"], {})
                talk = "\n".join(f"{t['role'].upper()}: {t['text']}" for t in c["conversation"])
                acts = "; ".join(f"{t['name']} {list(t['args'].values())}" for t in o.get("tool_calls", []))
                w.writerow({**{k: c[k] for k in COLS[:3]}, "conversation": talk, "agent_actions": acts,
                            "agent_decision": o.get("decision", "MISSING"),
                            "agent_answer": o.get("answer", "")})
                n += 1
    print(f"Wrote {n} rows to {a.sheet}")


if __name__ == "__main__":
    main()
