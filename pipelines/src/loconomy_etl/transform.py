from collections import defaultdict
from decimal import Decimal
from statistics import median

from .normalize import SALE_COLUMNS, STORE_COLUMNS, flag


def commercial_mart(facts: list[dict]) -> list[dict]:
    sales, shops = {}, {}
    for row in facts:
        key = (row["spatial_grain"], row.get("verified_space_code", row["raw_space_code"]),
               row["quarter"], row["industry_code"], row["extra_dimension_key"])
        target = sales if row["source"].startswith("C-SALES-") else shops
        if key in target:
            raise ValueError("duplicate commercial observation after source or map join")
        target[key] = row
    output = []
    for key in sorted(sales.keys() | shops.keys()):
        space_kind, code, quarter, industry, extra_key = key
        if extra_key:
            # Non-empty extra dimensions are not known to be safely additive.
            raise ValueError("unapproved extra dimension cannot enter quarterly Mart")
        sales_row, shop_row = sales.get(key), shops.get(key)
        measures = {n: (sales_row or {}).get(n) for n in SALE_COLUMNS}
        measures.update({n: (shop_row or {}).get(n) for n in STORE_COLUMNS})
        flags = {
            n: flag(v, reason="SOURCE_NULL" if (sales_row if n in SALE_COLUMNS else shop_row)
                    else "UNKNOWN")
            for n, v in measures.items()
        }
        total_stores = measures["similar_store_count"]
        for result, source in [("opening_rate", "opening_store_count"),
                               ("closing_rate", "closing_store_count")]:
            count = measures[source]
            # Reported rates remain separate. Invalid denominator yields no result.
            value = Decimal(count) / Decimal(total_stores) if (
                count is not None and total_stores is not None and 0 <= count <= total_stores
                and total_stores > 0
            ) else None
            measures[result] = value
            flags[result] = flag(value, status="DERIVED", reason="INSUFFICIENT_INPUT")
        output.append({"spatial_grain": space_kind, "space_code": code, "quarter": quarter,
                       "industry_code": industry, **measures, "metric_status": flags})
    for metric in ("estimated_sales_krw", "estimated_sales_count", "store_count",
                   "similar_store_count", "opening_store_count", "closing_store_count"):
        if sum(x[metric] for x in facts if x.get(metric) is not None) != sum(
            x[metric] for x in output if x[metric] is not None
        ):
            raise ValueError("commercial totals changed across the outer join")
    return output


def residential_mart(trades: list[dict], *, mappings: dict[str, str]) -> tuple[list[dict], dict]:
    found = set()
    matched: dict[tuple[str, str], list[dict]] = defaultdict(list)
    report = dict(active=0, cancelled=0, unknown=0, unmapped=0, active_krw=0,
                  mapped_krw=0, unmapped_krw=0)
    for row in trades:
        key = row["source_record_key"]
        if key in found:
            raise ValueError("duplicate source transaction ID")
        found.add(key)
        status = row["transaction_status"]
        report[status.lower()] += 1
        if status != "ACTIVE":
            continue
        value = row["sale_price_krw"]
        report["active_krw"] += value
        code = mappings.get(key)
        if code is None:
            report["unmapped"] += 1
            report["unmapped_krw"] += value
            continue
        report["mapped_krw"] += value
        matched[(code, row["quarter"])].append(row)
    output = []
    for (code, q), rows in sorted(matched.items()):
        n = len(rows)
        prices = [Decimal(x["sale_price_krw"]) for x in rows]
        units = [p / x["exclusive_area_m2"] for p, x in zip(prices, rows, strict=True)]
        stats = {
            "transaction_count": n, "total_sale_price_krw": sum(prices), "sample_count": n,
            "median_price_krw": median(prices), "mean_price_krw": sum(prices) / n,
            "median_price_per_m2_krw": median(units), "mean_price_per_m2_krw": sum(units) / n,
        }
        output.append({"region_code": code, "quarter": q, "property_type_code": "APARTMENT",
                       **stats, "metric_status": {k: flag(v, status="DERIVED") for k, v in stats.items()}})
    if sum(x["transaction_count"] for x in output) + report["unmapped"] != report["active"]:
        raise ValueError("transaction count changed across region assignment")
    if report["mapped_krw"] + report["unmapped_krw"] != report["active_krw"]:
        raise ValueError("transaction totals changed across region assignment")
    return output, report
