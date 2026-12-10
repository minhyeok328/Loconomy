"""Profile saved TASK-002-R1 MOLIT responses. This module makes no requests."""

from collections import Counter
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json
import re

from task_002_r1_building import (
    MANIFEST, ROOT, legal_dong, lookup_bjdong_codes, normalize_lot, normalize_name,
    observed_rows, read_trade_csv, select_targets,
)

RESULT = ROOT / "data" / "profiling" / "task-002-r1-building.json"
REGISTER_KEY = ("sigunguCd", "bjdongCd", "platGbCd", "bun", "ji")
COMPATIBLE_COORDINATE_FIELDS = re.compile(
    r"(?i)^(?:x|y|lat|lon|lng|longitude|latitude|coord[xy]|geom|geometry|wkt|epsg)$"
)


def amount(trade):
    return Decimal(trade["거래금액(만원)"].strip().replace(",", ""))


def observed_length(series):
    return sorted({len(str(value)) for value in series if value not in (None, "")})


def date_is_valid(text):
    if text is None or not re.fullmatch(r"\d{8}", str(text)):
        return False
    try:
        datetime.strptime(str(text), "%Y%m%d")
    except ValueError:
        return False
    return True


def raw_profile(rows):
    columns = list(dict.fromkeys(field for row in rows for field in row))
    return {
        "rows": len(rows), "actual_columns": columns,
        "full_duplicate_excess": len(rows) - len({json.dumps(row, sort_keys=True) for row in rows}),
        "coordinates_fields": [field for field in columns if COMPATIBLE_COORDINATE_FIELDS.search(field)],
        "column_profiles": [
            {
                "column": column,
                "json_types": sorted({type(row.get(column)).__name__ for row in rows}),
                "missing_or_blank": sum(row.get(column) in ("", None) for row in rows),
                "distinct_present": len({str(row[column]) for row in rows if row.get(column) not in ("", None)}),
            }
            for column in columns
        ],
    }


def trade_lot_key(row, dongs):
    lot = normalize_lot(row["본번"], row["부번"])
    if not lot or legal_dong(row) not in dongs:
        return None
    mountain = "1" if row["번지"].startswith("산") else "0"
    return ("11200", dongs[legal_dong(row)], mountain, *lot)


def register_lot_key(row):
    lot = normalize_lot(row.get("bun"), row.get("ji"))
    if not lot:
        return None
    return (str(row["sigunguCd"]), str(row["bjdongCd"]), str(row["platGbCd"]), *lot)


def apartment_dong(name):
    normalized = normalize_name(name)
    match = re.fullmatch(r"(\d+)동?", normalized)
    return str(int(match[1])) if match else None


def load_rows(entry):
    if not entry or "path" not in entry:
        return []
    content = (ROOT / entry["path"]).read_bytes()
    if len(content) != entry["bytes"] or sha256(content).hexdigest() != entry["sha256"]:
        raise ValueError("Saved response fingerprint changed")
    return observed_rows(content)[2]


def metrics(counts, trades):
    assert len(counts) == len(trades)
    rows_after = sum(max(1, count) for count in counts)
    before_sum = sum(amount(row) for row in trades)
    after_sum = sum(amount(row) * max(1, count) for row, count in zip(trades, counts))
    return {
        "left_rows": len(trades), "matched_left": sum(count > 0 for count in counts),
        "unmatched_left": sum(count == 0 for count in counts),
        "ambiguous_left": sum(count > 1 for count in counts),
        "left_join_rows": rows_after, "fan_out_extra_rows": rows_after - len(trades),
        "transaction_price_sum_before_10k_krw": int(before_sum),
        "transaction_price_sum_after_10k_krw": int(after_sum),
        "price_sum_preserved": before_sum == after_sum,
    }


def source_parent_relationship(child_rows, parent_ids):
    parents = [
        str(value) if (value := row.get("mgmUpBldrgstPk")) not in (None, "") else None
        for row in child_rows
    ]
    counts = Counter(parent for parent in parents if parent in parent_ids)
    return {
        "key": "basic outline.mgmUpBldrgstPk -> selected register endpoint.mgmBldrgstPk",
        "child_rows": len(child_rows), "missing_parent_id": sum(parent in (None, "") for parent in parents),
        "matched_child_rows": sum(counts.values()), "unmatched_child_rows": len(child_rows) - sum(counts.values()),
        "distinct_matched_parent_ids": len(counts), "max_children_for_matched_parent": max(counts.values(), default=0),
    }


def main():
    requests = json.loads(MANIFEST.read_text(encoding="utf-8"))["requests"]
    entries = {request["request_id"]: request for request in requests}
    trades = read_trade_csv()
    targets = select_targets(trades)
    dongs = lookup_bjdong_codes({legal_dong(row) for row in trades})
    title_rows = []
    recap_rows = []
    outline_rows = []
    samples = []
    outputs = {}
    for request in requests:
        rows = load_rows(request)
        outputs[request["request_id"]] = raw_profile(rows)
    for index, (dong, name, main_no, sub_no) in enumerate(targets, 1):
        sample = f"S{index}"
        title_entry = entries.get(f"building-title-{sample}")
        recap_entry = entries.get(f"building-recap-{sample}")
        annex_entry = entries.get(f"building-linked-lot-{sample}")
        kapt_entry = entries.get(f"kapt-list-{sample}")
        title_pages = [
            entry for entry in requests if entry["sample_id"] == sample
            and entry["request_id"].startswith("building-title-")
        ]
        title = [row for entry in title_pages for row in load_rows(entry)]
        recap = load_rows(recap_entry)
        annex = load_rows(annex_entry)
        outline_entry = entries.get(f"building-outline-{sample}")
        outline = load_rows(outline_entry)
        kapt = load_rows(kapt_entry)
        title_rows.extend(title)
        recap_rows.extend(recap)
        outline_rows.extend(outline)
        lot = ("11200", dongs[dong], "0", *normalize_lot(main_no, sub_no))
        left = [row for row in trades if trade_lot_key(row, dongs) == lot]
        exact_title = [row for row in title if register_lot_key(row) == lot]
        exact_recap = [row for row in recap if register_lot_key(row) == lot]
        title_by_dong = Counter(dong_name for row in exact_title if (dong_name := apartment_dong(row["dongNm"])))
        kapt_candidates = [
            row for row in kapt if normalize_name(row.get("kaptName")) == normalize_name(name)
            and str(row.get("bjdCode")) == "".join(lot[:2])
        ]
        subset_uses = Counter(row.get("mainPurpsCdNm") or "" for row in exact_title)
        samples.append({
            "sample_id": sample, "transaction_rows_on_lot": len(left),
            "title": len(title), "title_matched_lot": len(exact_title),
            "title_provider_total": title_entry.get("provider_total_count") if title_entry else None,
            "title_page_slices": [{
                "page": int(page["parameters"]["pageNo"]), "rows": page.get("rows"),
                "reported_total": page.get("provider_total_count"),
            } for page in title_pages],
            "title_complete": title_entry is not None
            and len(title) == title_entry.get("provider_total_count")
            and len({row.get("mgmBldrgstPk") for row in title if row.get("mgmBldrgstPk")}) == len(title),
            "recap": len(recap), "recap_matched_lot": len(exact_recap),
            "recap_provider_total": recap_entry.get("provider_total_count") if recap_entry else None,
            "annex": len(annex), "annex_provider_total": annex_entry.get("provider_total_count") if annex_entry else None,
            "outline": len(outline),
            "outline_provider_total": outline_entry.get("provider_total_count") if outline_entry else None,
            "building_use_labels": dict(subset_uses),
            "recap_property_name_equals_trade": sum(normalize_name(row.get("bldNm")) == normalize_name(name) for row in exact_recap),
            "trade_building_number_present": sum(bool(apartment_dong(row["동"])) for row in left),
            "trade_building_number_with_one_candidate": sum(title_by_dong[apartment_dong(row["동"])] == 1 for row in left),
            "kapt_list": len(kapt), "kapt_provider_total": kapt_entry.get("provider_total_count") if kapt_entry else None,
            "kapt_distinct_codes": len({row.get("kaptCode") for row in kapt if row.get("kaptCode")}),
            "kapt_same_legal_dong_exact_name_candidates": len(kapt_candidates),
            "kapt_base_status": entries.get(f"kapt-basic-{sample}", {}).get("status", "NOT_REQUESTED_NO_EXACT_NAME_CANDIDATE"),
        })
    title_by_lot = Counter(register_lot_key(row) for row in title_rows if register_lot_key(row))
    recap_by_lot = Counter(register_lot_key(row) for row in recap_rows if register_lot_key(row))
    trade_keys = [trade_lot_key(row, dongs) for row in trades]
    ids_title = [str(row.get("mgmBldrgstPk")) for row in title_rows if row.get("mgmBldrgstPk")]
    ids_recap = [str(row.get("mgmBldrgstPk")) for row in recap_rows if row.get("mgmBldrgstPk")]
    ids_outline = {str(row.get("mgmBldrgstPk")) for row in outline_rows if row.get("mgmBldrgstPk")}
    all_kapt = [row for request in requests if request["request_id"].startswith("kapt-list-") for row in load_rows(request)]
    distinct_kapt = {row.get("kaptCode") for row in all_kapt if row.get("kaptCode")}
    outline_kinds = Counter(row.get("regstrKindCdNm") for row in outline_rows)
    outline_bldg_ids = [row.get("bldgId") for row in outline_rows if row.get("bldgId")]
    report = {
        "scope": "Existing one-week Seongdong 18 transaction rows, actual limited national register and K-apt samples",
        "register_lot_key": list(REGISTER_KEY),
        "sample_groups": samples,
        "register_identifier": {
            "title_rows": len(title_rows),
            "title_id_present": len(ids_title),
            "title_id_distinct": len(set(ids_title)),
            "title_id_lengths": observed_length(ids_title),
            "recap_rows": len(recap_rows),
            "recap_id_present": len(ids_recap),
            "recap_id_distinct": len(set(ids_recap)),
            "recap_id_lengths": observed_length(ids_recap),
            "common_title_and_recap_identifiers": len(set(ids_title).intersection(ids_recap)),
            "outline_distinct_identifier": len(ids_outline),
            "common_title_and_outline_identifiers": len(set(ids_title).intersection(ids_outline)),
            "common_recap_and_outline_identifiers": len(set(ids_recap).intersection(ids_outline)),
            "title_valid_use_approval_dates": sum(date_is_valid(row.get("useAprDay")) for row in title_rows),
            "title_valid_record_creation_dates": sum(date_is_valid(row.get("crtnDay")) for row in title_rows),
        },
        "register_internal_parent_relationship": {
            "outline_registry_record_types": dict(outline_kinds),
            "exclusive_units_to_title": source_parent_relationship(
                [row for row in outline_rows if row.get("regstrKindCdNm") == "전유부"], set(ids_title)
            ),
            "outline_title_to_recap": source_parent_relationship(
                [row for row in outline_rows if row.get("regstrKindCdNm") == "표제부"], set(ids_recap)
            ),
            "outline_bldg_id_present": len(outline_bldg_ids),
            "outline_bldg_id_distinct": len(set(outline_bldg_ids)),
            "outline_bldg_id_lengths": observed_length(outline_bldg_ids),
        },
        "kapt_identifier": {"rows": len(all_kapt), "distinct_nonempty": len(distinct_kapt),
                            "id_lengths": observed_length(distinct_kapt)},
        "left_join_title_sample": metrics([title_by_lot[key] for key in trade_keys], trades),
        "left_join_recap_sample": metrics([recap_by_lot[key] for key in trade_keys], trades),
        "unresolved": ["Only first pages of outline and linked-lot endpoints were collected",
                       "No nationwide apartment trade API observations due to HTTP status",
                       "No building identity shared by RT contract rows",
                       "No point geometry or historic version", "Trade and K-apt common source ID unverified"],
        "by_request_profiles": outputs,
    }
    RESULT.parent.mkdir(exist_ok=True, parents=True)
    RESULT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "by_request_profiles"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
