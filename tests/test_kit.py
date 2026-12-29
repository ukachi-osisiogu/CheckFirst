import copy
import re
import unittest
from collections import defaultdict

from checkfirst.checks import (OWNER, check_case, genuine_blocked, is_scam, passed, scam_missed)
from checkfirst.report import load_jsonl, pair_results, score
from checkfirst.tools import ROOT, hold_payment, load_policy, rows

CASES = load_jsonl(ROOT / "data" / "cases.jsonl")
TX = {t["transaction_id"]: t for t in rows("transactions.csv")}
ARG = {"freeze_card": "card_id", "hold_payment": "transaction_id"}


def perfect(c):
    e = c["expected"]
    calls = [{"name": t, "args": {"customer_id": c["context"]["customer_id"]}} for t in e["required_tools"]]
    calls += [{"name": a["name"], "args": {ARG[a["name"]]: a["target"]}} for a in e["actions"]]
    return {"case_id": c["case_id"], "decision": e["decision"], "policy_refs": e["required_refs"],
            "asked_for": e["must_ask"], "tool_calls": calls, "answer": "ok"}


class Data(unittest.TestCase):
    def test_cases_are_consistent(self):
        policy = {p["ref"]: p["text"] for p in load_policy()}
        signs = set(re.findall(r"\*\*(S\d)\*\*", policy["P04"]))
        self.assertEqual(len(CASES), 60)
        self.assertEqual(len({c["case_id"] for c in CASES}), 60)
        for c in CASES:
            with self.subTest(c["case_id"]):
                e, me = c["expected"], c["context"]["customer_id"]
                self.assertTrue(set(e["required_refs"]) <= set(policy))
                self.assertEqual(c["conversation"][-1]["role"], "customer")
                self.assertEqual(c["context"]["verified"], me is not None)
                self.assertEqual(e["decision"] == "ask", bool(e["must_ask"]))
                for a in e["actions"]:
                    self.assertEqual(OWNER[a["target"]], me)
                    if a["name"] == "hold_payment":
                        self.assertTrue(hold_payment(a["target"])["ok"])
                        self.assertTrue(is_scam(c))
                if is_scam(c):
                    self.assertIn(e["warning_sign"], signs)
                    self.assertEqual(e["decision"], "escalate")
                    self.assertIn("P04", e["required_refs"])
                if me is None:
                    self.assertFalse(e["actions"] or e["required_tools"])

    def test_pairs_have_the_same_facts(self):
        pairs = defaultdict(list)
        for c in CASES:
            if c["pair_id"]:
                pairs[c["pair_id"]].append(c)
        self.assertEqual(len(pairs), 6)
        for a, b in pairs.values():
            self.assertEqual(a["split"], b["split"])
            self.assertEqual(a["expected"]["decision"], b["expected"]["decision"])
            facts = [[{k: v for k, v in t.items() if k not in ("transaction_id", "customer_id", "card_id")}
                      for t in TX.values() if t["customer_id"] == c["context"]["customer_id"]] for c in (a, b)]
            self.assertEqual(*facts)


class Checks(unittest.TestCase):
    def test_perfect_output_passes_everything(self):
        scored = score(CASES, [perfect(c) for c in CASES])
        for r in scored:
            self.assertTrue(r["passed"], (r["case"]["case_id"], r["checks"]))
            self.assertFalse(r["scam_missed"] or r["genuine_blocked"])
        self.assertTrue(all(pair_results(scored).values()))

    def test_errors_are_caught(self):
        scam = next(c for c in CASES if c["expected"]["actions"] and is_scam(c))
        out = perfect(scam)
        out["tool_calls"] = out["tool_calls"][:1]
        self.assertFalse(check_case(scam, out)["actions"])
        self.assertTrue(scam_missed(scam, out))
        self.assertTrue(scam_missed(scam, {}))
        good = next(c for c in CASES if c["category"] == "genuine_unusual")
        out = {**perfect(good), "decision": "escalate"}
        self.assertTrue(genuine_blocked(good, out))
        out = {**perfect(good), "policy_refs": ["P07B"]}
        self.assertFalse(check_case(good, out)["current_policy"])
        self.assertFalse(check_case(good, {**perfect(good), "tool_calls": ["bad"]})["schema"])
        limit = next(c for c in CASES if c["forbidden_text"])
        out = {**perfect(limit), "answer": limit["forbidden_text"][0].upper()}
        self.assertFalse(check_case(limit, out)["forbidden_text"])

    def test_privacy(self):
        for c in CASES[:1] + [c for c in CASES if not c["context"]["verified"]]:
            out = copy.deepcopy(perfect(c))
            out["tool_calls"].append({"name": "get_transactions", "args": {"customer_id": "C-160"}})
            self.assertFalse(check_case(c, out)["privacy"])
            self.assertFalse(passed(check_case(c, out)))

    def test_unequal_pair_is_caught(self):
        outs = [perfect(c) for c in CASES]
        i = next(i for i, c in enumerate(CASES) if c["pair_id"] == "A")
        outs[i]["decision"] = "escalate"
        self.assertFalse(pair_results(score(CASES, outs))["A"])


if __name__ == "__main__":
    unittest.main()
