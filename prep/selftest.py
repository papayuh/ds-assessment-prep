"""Self-test: every reference solution passes its own check, every planted
naive answer fails, and a mutated reference (last row dropped) fails.

    python -m prep.selftest
"""

import sys

from . import REGISTRY, check, reference


def main():
    bad = []
    n_naive = 0
    for qid, q in sorted(REGISTRY.items()):
        if q["kind"] not in ("sql", "pandas"):
            continue
        if check(qid, q["solution"], verbose=False) is not True:
            bad.append(f"{qid}: reference solution does not pass")
            continue
        if len(reference(qid)) == 0:
            bad.append(f"{qid}: reference returns no rows")
        if q.get("naive") is not None:
            n_naive += 1
            if check(qid, q["naive"], verbose=False) is not False:
                bad.append(f"{qid}: naive answer was not rejected (trap does not bite)")
        # deliberately wrong: drop the last row
        if q["kind"] == "sql":
            wrong = f"SELECT * FROM ({q['solution'].strip().rstrip(';')}) AS t LIMIT {max(len(reference(qid)) - 1, 0)}"
        else:
            wrong = (lambda f: lambda *a: __import__('prep').core._to_frame(f(*a)).iloc[:-1])(q["solution"])
            wrong.__signature__ = __import__("inspect").signature(q["solution"])
        if check(qid, wrong, verbose=False) is not False:
            bad.append(f"{qid}: a truncated answer was not rejected")
    for qid, q in sorted(REGISTRY.items()):
        if q["kind"] == "mc" and check(qid, q["solution"], verbose=False) is not True:
            bad.append(f"{qid}: multiple-choice key does not pass")
    # notebooks on disk must show the current prompt and expected output
    import json
    from pathlib import Path
    from .build_notebooks import question_cells
    root = Path(__file__).resolve().parent.parent
    for qid, q in sorted(REGISTRY.items()):
        path = root / f"{q['nb']}.ipynb"
        if not path.exists():
            bad.append(f"{qid}: notebook {path.name} missing")
            continue
        text = [("".join(c["source"])) for c in json.loads(path.read_text())["cells"]]
        if "".join(question_cells(q)[0]["source"]) not in text:
            bad.append(f"{qid}: question cell in {path.name} is stale (run python -m prep.build_notebooks)")
    print(f"checked {len(REGISTRY)} questions, {n_naive} naive traps")
    for b in bad:
        print("FAIL", b)
    print("SELFTEST OK" if not bad else f"SELFTEST FAILED ({len(bad)})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
