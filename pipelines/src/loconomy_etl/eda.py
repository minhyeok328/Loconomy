from collections import Counter, defaultdict
from decimal import Decimal


def label_signals(sales_yoy, stores_yoy, closures, openings) -> dict:
    # These thresholds are DEC-19 research candidates, not final model settings.
    signals = [
        None if sales_yoy is None else sales_yoy <= Decimal("-0.10"),
        None if stores_yoy is None else stores_yoy <= Decimal("-0.05"),
        None if closures is None or openings is None else closures > openings,
    ]
    complete = all(s is not None for s in signals)
    event = True if signals.count(True) >= 2 else False if signals.count(False) >= 2 else None
    return dict(signals=signals, candidate_event=event, default_eligible=complete,
                default_label=int(bool(event)) if complete else None)


def counts_by_quarter(mart: list[dict]) -> list[dict]:
    groups: dict[tuple, Counter] = defaultdict(Counter)
    for r in mart:
        counts = groups[r["spatial_grain"], r["quarter"], r["industry_code"]]
        counts["rows"] += 1
        counts["sales_observed"] += r["estimated_sales_krw"] is not None
        counts["sales_zero"] += r["estimated_sales_krw"] == 0
        counts["stores_observed"] += r["store_count"] is not None
        counts["sales_and_stores"] += r["estimated_sales_krw"] is not None and r["store_count"] is not None
        counts["open_close_observed"] += (
            r["opening_store_count"] is not None and r["closing_store_count"] is not None
        )
    return [{"grain": k[0], "quarter": k[1], "industry": k[2], **v} for k, v in sorted(groups.items())]


def counts_of_eligibility(mart: list[dict]) -> list[dict]:
    """Source-native diagnostics only; never imply PIT or serving eligibility."""
    groups: dict[tuple[str, str, str], Counter] = defaultdict(Counter)
    for r in mart:
        counts = groups[r["spatial_grain"], r["quarter"], r["industry_code"]]
        counts["rows"] += 1
        counts["opening_close_pair_observed"] += (
            r["opening_store_count"] is not None and r["closing_store_count"] is not None
        )
        counts["store_lt_5_candidate_warning"] += (
            r["similar_store_count"] is not None and r["similar_store_count"] < 5
        )
        counts["reported_opening_gt_100pct"] += (
            r["reported_opening_rate"] is not None and r["reported_opening_rate"] > 1
        )
        counts["reported_closing_gt_100pct"] += (
            r["reported_closing_rate"] is not None and r["reported_closing_rate"] > 1
        )
    return [{"grain": k[0], "quarter": k[1], "industry": k[2], **v} for k, v in sorted(groups.items())]
