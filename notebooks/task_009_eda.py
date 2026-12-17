"""Seoul Loconomy EDA. Fixed verified 2021–24 extract, aggregate outputs only."""

import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import StatisticsError, correlation, median, quantiles

from loconomy_etl.source_index import hash_file
from task_009_eda_extract import extract
from task_009_eda_render import render
from task_009_track_a_input import tag

INDUSTRIES = {"food": "CS100001", "hair": "CS200028", "coffee": "CS100010"}
PRE = 2024 * 4
QUARTERS = range(2021 * 4, 2025 * 4)
PROTOCOL_SHA = "275508b86f8920005f4a378713d033ebbf1014470e1e1d27b33e9690bada635a"


def fractional_change(a, b):
    if a is None or b is None or not isfinite(a) or not isfinite(b) or a <= 0 or b < 0:
        return None
    return b / a - 1


def coverage(housing, sales, quarters):
    # Deliberately not a census denominator: union of keys supplied by the selected sources.
    out = []
    for q in quarters:
        homes = {d: v for (d, p), v in housing.items() if p == q}
        shops = {
            name: {d: v for (d, p, i), v in sales.items() if p == q and i == code}
            for name, code in INDUSTRIES.items()
        }
        union = set(homes).union(*[set(v) for v in shops.values()])
        large = {d for d, (_, n) in homes.items() if n >= 10}
        report = {
            "housing": {"observed": len(homes), "missing": len(union) - len(homes)},
            "housing10": {"observed": len(large), "missing": len(union) - len(large)},
        }
        for name, v in shops.items():
            observed = {d for d, value in v.items() if value is not None}
            report[name] = {
                "observed": len(observed),
                "zero": sum(x == 0 for x in v.values()),
                "source_null": sum(x is None for x in v.values()),
                "missing": len(union) - len(observed),
                "standardized_with_housing10": len(large.intersection(observed)),
            }
        out.append(
            {"period": tag(q) if q > 8000 else str(q), "denominator": len(union), "series": report}
        )
    return out


def grouping(n):
    return "1–9" if n < 10 else "10–19" if n < 20 else "20–49" if n < 50 else "50+"


def volume_groups(housing):
    out = []
    for label, pre in (("2021~23", True), ("2024", False)):
        groups = {g: [] for g in ("10–19", "20–49", "50+", "1–9")}
        for (d, q), (a, n) in housing.items():
            if (q < PRE) != pre or (q + 1 < PRE) != pre or (d, q + 1) not in housing:
                continue
            b, _ = housing[d, q + 1]
            v = fractional_change(a, b)
            if v is not None:
                groups[grouping(n)].append(100 * abs(v))
        total = sum(map(len, groups.values()))
        out.append(
            {
                "period": label,
                "total": total,
                "rows": [
                    {
                        "tier": k,
                        "n": len(v),
                        "share": len(v) / total if total else None,
                        "median_abs_pct": median(v) if v else None,
                        "p75_abs_pct": quantiles(v, n=4, method="inclusive")[2]
                        if len(v) >= 2
                        else None,
                    }
                    for k, v in groups.items()
                ],
            }
        )
    return out


def lead_lag(housing, sales):
    # Pre-change only, same exact sample at -1, 0 and +1, no interpolation or zero fill.
    pairs, direction = [], (-1, 0, 1)
    for (d, q), (h, h_n) in housing.items():
        if q + 1 >= PRE or (d, q - 1) not in housing:
            continue
        prev, prev_n = housing[d, q - 1]
        if min(h_n, prev_n) < 10:
            continue
        hp = fractional_change(prev, h)
        opts = tuple(
            fractional_change(
                sales.get((d, q + k - 1, "CS100010")), sales.get((d, q + k, "CS100010"))
            )
            for k in direction
        )
        if hp is None or any(x is None for x in opts):
            continue
        pairs.append((hp, opts))
    rr = []
    for i, lag in enumerate(direction):
        try:
            rho = correlation([v[0] for v in pairs], [v[1][i] for v in pairs])
        except StatisticsError:
            rho = None
        rr.append({"lag": lag, "n": len(pairs), "r": rho})
    return {"n": len(pairs), "lags": rr}


def timeline(city, sales):
    out = []
    for q, (p, n) in sorted(city.items()):
        sums = {}
        for name, code in INDUSTRIES.items():
            v = [m for (d, p, i), m in sales.items() if p == q and i == code and m is not None]
            sums[name] = {"total_krw": sum(v) if v else None, "n": len(v)}
        out.append(
            {"period": tag(q), "median_krw_per_sqm": round(p), "active_trades": n, "sales": sums}
        )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = Path.cwd()
    spec = repo / "docs/ml/task-009-track-a-protocol.json"
    if hash_file(spec) != PROTOCOL_SHA:
        raise ValueError("source verification protocol differs")
    if args.out.resolve().is_relative_to(args.raw.resolve()) or args.out.exists():
        raise ValueError("choose a fresh report folder outside the Raw sources")
    settings = json.loads(spec.read_text(encoding="utf-8"))
    home, sales, city, counts, checked = extract(repo, args.raw, settings)
    report = {
        "period": ["2021Q1", "2024Q4"],
        "holdout_opened": False,
        "verified_files": checked,
        "mapping_counts": counts,
        "coverage": coverage(home, sales, QUARTERS),
        "timeline": timeline(city, sales),
        "volume": volume_groups(home),
        "lag": lead_lag(home, sales),
    }
    args.out.mkdir(parents=True)
    (args.out / "loconomy-eda.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (args.out / "loconomy-eda.html").write_text(render(report), encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "quarters": len(report["coverage"]),
                "hashes": checked,
                "trades": counts.get("active"),
                "lag_n": report["lag"]["n"],
                "holdout_opened": False,
            }
        )
    )


if __name__ == "__main__":
    main()
