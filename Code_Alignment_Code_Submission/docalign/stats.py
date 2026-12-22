"""Small-n paired statistics: per-case tables, paired differences, case-clustered bootstrap CIs."""
from __future__ import annotations
import random, statistics
from collections import defaultdict

def per_case_table(rows: list[dict], metric: str) -> dict[str, dict[str, list[float]]]:
    t: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        v = r.get(metric)
        if v is not None:
            t[r["case_id"]][r["strategy"]].append(float(v))
    return t

def case_means(rows: list[dict], metric: str) -> dict[str, dict[str, float]]:
    return {c: {s: statistics.mean(v) for s, v in d.items()} for c, d in per_case_table(rows, metric).items()}

def paired_difference(rows: list[dict], metric: str, a: str, b: str, n_boot: int = 5000, seed: int = 20261026) -> dict:
    """Mean over cases of (case-mean_a - case-mean_b) with a case-clustered bootstrap CI.
    With n=5 cases the CI is exploratory; the bootstrap resamples CASES with replacement."""
    cm = case_means(rows, metric)
    cases = [c for c in cm if a in cm[c] and b in cm[c]]
    diffs = [cm[c][a] - cm[c][b] for c in cases]
    if not diffs:
        return {"metric": metric, "a": a, "b": b, "n_cases": 0}
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(len(diffs))] for _ in diffs]
        boots.append(statistics.mean(sample))
    boots.sort()
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]
    wins = sum(d > 0 for d in diffs); losses = sum(d < 0 for d in diffs); ties = sum(d == 0 for d in diffs)
    return {"metric": metric, "a": a, "b": b, "n_cases": len(diffs), "mean_diff": round(statistics.mean(diffs), 4),
            "median_diff": round(statistics.median(diffs), 4), "ci95_case_bootstrap": [round(lo, 4), round(hi, 4)],
            "cases_a_better": wins, "cases_b_better": losses, "ties": ties, "per_case_diff": {c: round(d, 4) for c, d in zip(cases, diffs)},
            "caveat": "exploratory: 5 repositories; bootstrap over cases assumes cases are exchangeable; repetitions within a case are not independent samples"}

def summarize(rows: list[dict], metrics: list[str]) -> list[dict]:
    out = []
    by = defaultdict(list)
    for r in rows:
        by[r["strategy"]].append(r)
    for s, rs in sorted(by.items()):
        ok = [r for r in rs if r.get("status") == "ok"]
        rec = {"strategy": s, "n_runs": len(rs), "n_ok": len(ok), "n_failed": len(rs) - len(ok)}
        for m in metrics:
            vals_all = [float(r[m]) for r in rs if r.get(m) is not None]
            vals_ok = [float(r[m]) for r in ok if r.get(m) is not None]
            rec[f"{m}_mean_all"] = round(statistics.mean(vals_all), 4) if vals_all else None
            rec[f"{m}_median_all"] = round(statistics.median(vals_all), 4) if vals_all else None
            rec[f"{m}_min_all"] = round(min(vals_all), 4) if vals_all else None
            rec[f"{m}_max_all"] = round(max(vals_all), 4) if vals_all else None
            rec[f"{m}_mean_ok"] = round(statistics.mean(vals_ok), 4) if vals_ok else None
        out.append(rec)
    return out
