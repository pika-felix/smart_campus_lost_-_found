"""Compare the matcher against a BM25 keyword-search baseline.

For every lost report we rank all found reports and look at where the true
match ends up. Metrics:
  Hit@1  share of lost reports whose true match is ranked first
  Hit@3  ... within the top 3
  MRR    mean reciprocal rank (1 / rank of the true match), 1.0 is perfect

Usage:  python -m eval.evaluate [path/to/dataset.json] [--details]
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lostfound import matching  # noqa: E402
from lostfound.baseline import BM25  # noqa: E402

DEFAULT = Path(__file__).with_name("dataset.json")


def rank_of(true_id, ranked_ids):
    return ranked_ids.index(true_id) + 1


def metrics(ranks, n_candidates):
    n = len(ranks)
    return {
        "Hit@1": sum(r == 1 for r in ranks) / n,
        "Hit@3": sum(r <= 3 for r in ranks) / n,
        "MRR": sum(1 / r for r in ranks) / n,
        "mean rank": sum(ranks) / n,
    }


def bootstrap_mrr_diff(a, b, iters=5000, seed=0):
    """95% CI of MRR(a) - MRR(b) by paired bootstrap over lost reports."""
    rng = random.Random(seed)
    n = len(a)
    diffs = []
    for _ in range(iters):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(sum(1 / a[i] - 1 / b[i] for i in idx) / n)
    diffs.sort()
    return diffs[int(0.025 * iters)], diffs[int(0.975 * iters)]


def run(path=DEFAULT, details=False):
    data = json.loads(Path(path).read_text())
    found, lost = data["found"], data["lost"]
    bm25 = BM25(found)

    systems = {
        "Keyword search (BM25)": lambda q: [d["id"] for d, _ in bm25.rank(q)],
        "Matcher: text only": lambda q: [d["id"] for d, _ in matching.rank(
            q, found, weights={"description": 1})],
        "Matcher: no time check": lambda q: [d["id"] for d, _ in matching.rank(
            q, found, weights={**matching.WEIGHTS, "time": 0})],
        "Matcher: full": lambda q: [d["id"] for d, _ in matching.rank(q, found)],
    }

    all_ranks = {}
    for name, fn in systems.items():
        all_ranks[name] = [rank_of(q["match"], fn(q)) for q in lost]

    print(f"{len(lost)} lost reports, {len(found)} found reports "
          f"({len(found) - len(lost)} distractors)\n")
    header = f"{'System':<26}{'Hit@1':>8}{'Hit@3':>8}{'MRR':>8}{'mean rank':>11}"
    print(header)
    print("-" * len(header))
    for name, ranks in all_ranks.items():
        m = metrics(ranks, len(found))
        print(f"{name:<26}{m['Hit@1']:>8.2f}{m['Hit@3']:>8.2f}"
              f"{m['MRR']:>8.2f}{m['mean rank']:>11.1f}")

    full, base = all_ranks["Matcher: full"], all_ranks["Keyword search (BM25)"]
    lo, hi = bootstrap_mrr_diff(full, base)
    print(f"\nMRR improvement over keyword search: "
          f"{metrics(full, 0)['MRR'] - metrics(base, 0)['MRR']:+.2f} "
          f"(95% bootstrap CI {lo:+.2f} to {hi:+.2f})")
    better = sum(f < b for f, b in zip(full, base))
    worse = sum(f > b for f, b in zip(full, base))
    print(f"Per report: matcher ranked the true item higher in {better}, "
          f"lower in {worse}, same in {len(full) - better - worse}.")

    if details:
        print("\nPer-report ranks (keyword -> matcher):")
        by_id = {f["id"]: f for f in found}
        for q, b, f in zip(lost, base, full):
            mark = "  " if f == b else ("+ " if f < b else "- ")
            res = matching.score_pair(q, by_id[q["match"]])
            print(f"{mark}{q['id']} {q['description'][:40]:<40} "
                  f"{b:>3} -> {f:<3} score {res.score:>3}  "
                  f"{'; '.join(res.reasons[:3])}")
    return all_ranks


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    run(args[0] if args else DEFAULT, details="--details" in sys.argv)
