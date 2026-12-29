"""Agreement between two filled-in label files (two people, or you and an LLM judge).
python -m checkfirst.agreement labels/you.csv labels/other.csv
"""
import csv
import sys


def kappa(pairs):
    """Cohen's kappa: agreement beyond chance. 1 = perfect, 0 = chance level."""
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    labels = {x for p in pairs for x in p}
    chance = sum((sum(a == l for a, _ in pairs) / n) * (sum(b == l for _, b in pairs) / n) for l in labels)
    return None if chance == 1 else (observed - chance) / (1 - chance)


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = {r["case_id"]: r["verdict_pass_fail"].strip().lower() for r in csv.DictReader(fh)}
    bad = {k: v for k, v in rows.items() if v not in ("pass", "fail", "")}
    if bad:
        sys.exit(f"{path}: verdict must be pass or fail, found {bad}")
    return {k: v for k, v in rows.items() if v}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = read(sys.argv[1]), read(sys.argv[2])
    ids = sorted(a.keys() & b.keys())
    if not ids:
        sys.exit("No cases labelled in both files.")
    pairs = [(a[i], b[i]) for i in ids]
    k = kappa(pairs)
    print(f"Cases compared: {len(ids)}")
    print(f"Raw agreement:  {sum(x == y for x, y in pairs) / len(ids):.0%}")
    print("Cohen's kappa:  " + ("undefined (only one label used)" if k is None else f"{k:.2f}"))
    # File 1 is treated as the reference, normally your labels.
    for label in ("fail", "pass"):
        ref = [p for p in pairs if p[0] == label]
        if ref:
            print(f"File 2 agrees on {label}: {sum(x == y for x, y in ref)}/{len(ref)}")
    print("Disagreements:", ", ".join(i for i, (x, y) in zip(ids, pairs) if x != y) or "none")


if __name__ == "__main__":
    main()
