from collections import Counter, defaultdict
from statistics import median

from loconomy_etl.normalize import commercial, source_csv, transaction
from task_009_track_a_input import qi, read_addresses, txn_key, verify_sources


def extract(repo, raw, settings):
    years = settings["sources_years"]
    if years != [2021, 2022, 2023, 2024]:
        raise ValueError("EDA never reads target files from 2025 or later")
    specs, checked = verify_sources(repo, raw, years)
    primary, related = read_addresses(raw)
    excluded = set(settings["known_unresolved_geo_codes"])
    counts, prices, sales, city_values = Counter(), defaultdict(list), {}, defaultdict(list)
    for year in years:
        for source in ("R-APT", "C-SALES-DONG"):
            spec = specs[source, year]
            with source_csv(raw / spec["path"], source, spec["encoding"]) as (start, records):
                scanned = 0
                for line_no, raw_row in enumerate(records, start + 1):
                    scanned += 1
                    if source == "R-APT":
                        row = transaction(raw_row, line_no)
                        quarter = qi(row["quarter"])
                        if quarter // 4 != year:
                            raise ValueError("unexpected residential source year")
                        counts[row["transaction_status"].lower()] += 1
                        if row["transaction_status"] != "ACTIVE":
                            continue
                        unit_price = row["sale_price_krw"] / row["exclusive_area_m2"]
                        city_values[quarter].append(unit_price)
                        k = txn_key(row)
                        candidates = primary.get(k) or related.get(k) or set()
                        if len(candidates) != 1:
                            counts["ambiguous" if candidates else "not_matched"] += 1
                            continue
                        dong = next(iter(candidates))
                        if dong in excluded:
                            counts["known_geo_excluded"] += 1
                            continue
                        prices[dong, quarter].append(unit_price)
                        counts["mapped"] += 1
                    else:
                        row = commercial(raw_row, source, line_no)
                        if row is None:
                            continue
                        quarter = qi(row["quarter"])
                        if quarter // 4 != year:
                            raise ValueError("unexpected commercial source year")
                        dong = row["raw_space_code"]
                        k = (dong, quarter, row["industry_code"])
                        if k in sales:
                            raise ValueError("duplicate grain")
                        sales[k] = row["estimated_sales_krw"]
                if scanned != spec["expected_rows"]:
                    raise ValueError("source completeness check failed")
    assert counts["active"] == sum(
        counts[k] for k in ("mapped", "not_matched", "ambiguous", "known_geo_excluded")
    )
    assert counts["active"] == sum(map(len, city_values.values()))
    return (
        {k: (float(median(x)), len(x)) for k, x in prices.items()},
        sales,
        {q: (float(median(x)), len(x)) for q, x in city_values.items()},
        dict(counts),
        checked,
    )
