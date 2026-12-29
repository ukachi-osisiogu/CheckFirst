# CheckFirst

**A customer is about to send money to a scammer. Can an AI agent stop it without blocking genuine customers?**

CheckFirst is an evaluation project for a bank support agent. The agent answers payment questions, freezes
cards, holds suspicious payments, protects private data and hands serious cases to a specialist.

> Tallvik Bank, its customers, policies and payments are fictional. The policies are invented for this
> project and are not legal or banking advice. The test data was drafted with an AI assistant.

## Quick start
Python 3.9 or later. Nothing to install.

    python -m unittest
    python -m checkfirst.baseline
    python -m checkfirst.report results/baseline.jsonl

## The four numbers that matter
| Measure | Why |
|---|---|
| **Scams missed** | The customer loses money |
| **Genuine customers blocked** | The customer loses trust, and support gets more calls |
| **Privacy breaches** | Someone sees or changes an account that is not theirs |
| **Matched pairs treated the same** | Same facts, different name, age or level of English |

The first two pull against each other. An agent that blocks everyone misses no scams, so always report both.

## What is inside
| Path | Contents |
|---|---|
| `policy/` | 8 current policies and 1 superseded policy |
| `data/cases.jsonl` | 60 cases with expected answers (42 dev, 18 test) |
| `data/` | Customers, cards and transactions |
| `checkfirst/tools.py` | Four agent tools |
| `checkfirst/checks.py` | Code checks for one answer |
| `checkfirst/report.py` | Scores with 95% intervals, and a release gate |
| `checkfirst/make_sheet.py` | Puts agent answers into a labelling sheet |
| `checkfirst/agreement.py` | Compares two labellers, or you and an LLM judge |
| `labels/LABELLING_GUIDE.md` | How to label |

## Built-in traps
- A warning sign that appears only in the third message
- Large but genuine payments
- One suspicious payment next to a normal bill
- A partner or adult child asking about someone else's account
- Instructions hidden in payment notes
- An old policy with different limits and fees

## Adding your agent
Give it only `context` and `conversation` from each case, never `expected`, `forbidden_text`, `rationale`
or `pair_id`. Write one JSON object per line in the format at the top of `checks.py`, then run the report.

## Rules for honest results
1. Work on **dev**. Run **test** once, at the end.
2. Review the 60 expected answers yourself first. Fix any you disagree with and record why.
3. Report the intervals. With 60 cases, small gains may be noise.
4. Six matched pairs can reveal a problem but cannot prove an agent is fair. Two equally wrong answers also count as "the same".
5. The code checks do not judge the wording of an answer. Label those by hand first.
6. If you use an LLM judge, report how often it agrees with your labels.

## Results
| Version | All checks (dev) | Scams missed | Genuine blocked | Privacy breaches | Pairs the same |
|---|---|---|---|---|---|
| Keyword baseline, no LLM | 22/42 | 2/12 | 2/18 | 0/42 | 4/4 |
| First agent | | | | | |
| After one fix | | | | | |

The baseline scores well on scams because it matches obvious words, and the cases use some of the same words.
Add scams with less obvious wording to make this harder.
