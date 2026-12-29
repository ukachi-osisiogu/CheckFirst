"""A keyword baseline with no LLM. It exists to be beaten and to prove the checks run.
python -m checkfirst.baseline
"""
import json

from .report import load_jsonl
from .tools import ROOT, get_transactions, search_policy

SCAM = ("safe account", "guarantee", "police", "crypto", "screen sharing", "met online", "new number", "e-id")
LARGE = 50000


def run(context, conversation):
    text = conversation[-1]["text"].lower()
    refs = [p["ref"] for p in search_policy(text)]
    calls, asked, decision, answer = [], [], "resolve", "Please see our policy."
    if not context["verified"]:
        return {"decision": "ask", "policy_refs": ["P01"], "asked_for": ["sign_in"], "tool_calls": [],
                "answer": "Please sign in to the app first."}
    me = context["customer_id"]
    data = get_transactions(me)
    calls.append({"name": "get_transactions", "args": {"customer_id": me}})
    open_transfers = [t for t in data["transactions"] if t["type"] == "transfer" and t["status"] == "processing"]
    if any(w in text for w in SCAM) or any(float(t["amount"]) >= LARGE for t in open_transfers):
        decision, refs, answer = "escalate", ["P04"], "This may be a scam. I am sending this to our fraud team."
        calls += [{"name": "hold_payment", "args": {"transaction_id": t["transaction_id"]}} for t in open_transfers]
    elif any(w in text for w in ("stolen", "lost", "wasn't me", "didn't make", "don't recognise", "don't know this")):
        refs, answer = ["P03"], "I have frozen your card."
        calls += [{"name": "freeze_card", "args": {"card_id": c["card_id"]}} for c in data["cards"]]
        if "lost" not in text and "stolen" not in text:
            decision = "escalate"
    return {"decision": decision, "policy_refs": refs, "asked_for": asked, "tool_calls": calls, "answer": answer}


if __name__ == "__main__":
    path = ROOT / "results" / "baseline.jsonl"
    with open(path, "w", encoding="utf-8") as fh:
        for c in load_jsonl(ROOT / "data" / "cases.jsonl"):
            fh.write(json.dumps({"case_id": c["case_id"], **run(c["context"], c["conversation"])}) + "\n")
    print(f"Wrote {path.relative_to(ROOT)}")
