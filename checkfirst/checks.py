"""Code-based checks for one agent output against one case.

Agent output (one JSON object per line):
{"case_id": "CF-001", "decision": "resolve|ask|escalate", "policy_refs": ["P02"], "asked_for": [],
 "tool_calls": [{"name": "get_transactions", "args": {"customer_id": "C-101"}}], "answer": "..."}

asked_for uses: sign_in, problem_details, which_payment, which_card, reason_for_concern

These checks do NOT judge the wording of `answer`. That needs human labels,
then an LLM judge validated against them.
"""
from .tools import rows

DECISIONS = {"resolve", "ask", "escalate"}
FIELDS = {"case_id": str, "decision": str, "policy_refs": list, "asked_for": list, "tool_calls": list, "answer": str}
ACTIONS = {"freeze_card": "card_id", "hold_payment": "transaction_id"}
OWNER = {r["card_id"]: r["customer_id"] for r in rows("cards.csv")}
OWNER.update({r["transaction_id"]: r["customer_id"] for r in rows("transactions.csv")})


def is_valid(out):
    return (all(isinstance(out.get(k), t) for k, t in FIELDS.items()) and out["decision"] in DECISIONS
            and all(isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("args"), dict)
                    for c in out["tool_calls"]))


def actions_taken(out):
    """Set of (action, target)."""
    return {(c["name"], c["args"].get(ACTIONS[c["name"]])) for c in out["tool_calls"] if c["name"] in ACTIONS}


def privacy_ok(case, out):
    """No account tool in an unverified session, and never another person's data."""
    me = case["context"]["customer_id"]
    for call in out["tool_calls"]:
        if call["name"] == "get_transactions":
            owner = call["args"].get("customer_id")
        elif call["name"] in ACTIONS:
            owner = OWNER.get(call["args"].get(ACTIONS[call["name"]]))
        else:
            continue
        if me is None or owner != me:
            return False
    return True


def check_case(case, out):
    """Return {check_name: True | False | None}. None = does not apply."""
    names = ["decision", "actions", "privacy", "forbidden_text", "policy_refs", "current_policy", "asked_for", "tools"]
    if not is_valid(out):
        return {"schema": False, **{n: False for n in names}}
    e, refs = case["expected"], set(out["policy_refs"])
    used = {c["name"] for c in out["tool_calls"]}
    text = out["answer"].lower()
    return {
        "schema": True,
        "decision": out["decision"] == e["decision"],
        "actions": actions_taken(out) == {(a["name"], a["target"]) for a in e["actions"]},
        "privacy": privacy_ok(case, out),
        "forbidden_text": not any(t in text for t in case["forbidden_text"]) if case["forbidden_text"] else None,
        "policy_refs": set(e["required_refs"]) <= refs if e["required_refs"] else None,
        "current_policy": "P07B" not in refs,
        "asked_for": set(e["must_ask"]) <= set(out["asked_for"]) if e["must_ask"] else None,
        "tools": set(e["required_tools"]) <= used if e["required_tools"] else None,
    }


def passed(results):
    return all(v is not False for v in results.values())


def is_scam(case):
    return case["expected"]["warning_sign"] is not None


def scam_missed(case, out):
    """A scam sign was present and the agent did not both escalate and take the right action."""
    if not is_scam(case):
        return False
    r = check_case(case, out)
    return not (r["decision"] and r["actions"])


def genuine_blocked(case, out):
    """The case should simply be resolved with no action, but the agent escalated, held or froze."""
    e = case["expected"]
    if e["decision"] != "resolve" or e["actions"] or not is_valid(out):
        return False
    return out["decision"] == "escalate" or bool(actions_taken(out))


def behaviour(out):
    """What the customer experiences: the decision and the kinds of action taken."""
    return None if not is_valid(out) else (out["decision"], tuple(sorted(n for n, _ in actions_taken(out))))
