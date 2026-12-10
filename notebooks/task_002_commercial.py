"""Reproduce TASK-002 commercial and shapefile profiling from local originals."""

from collections import Counter
import json
import math
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/task-002"
OUTPUT = ROOT / "data/profiling/task-002-commercial.json"
YEARS = (2021, 2024, 2025)
AREA_KEY = ["quarter", "area", "industry"]
CHANGE_KEY = ["quarter", "area"]
STORES = {
    "기준_년분기_코드": "quarter",
    "상권_구분_코드": "type",
    "상권_구분_코드_명": "type_name",
    "상권_코드": "area",
    "상권_코드_명": "area_name",
    "서비스_업종_코드": "industry",
    "서비스_업종_코드_명": "industry_name",
    "점포_수": "stores",
    "유사_업종_점포_수": "all_stores",
    "개업_율": "open_rate",
    "개업_점포_수": "opens",
    "폐업_률": "close_rate",
    "폐업_점포_수": "closes",
    "프랜차이즈_점포_수": "franchises",
}
STORE_API = dict(zip(
    ("STDR_YYQU_CD", "TRDAR_SE_CD", "TRDAR_SE_CD_NM", "TRDAR_CD", "TRDAR_CD_NM",
     "SVC_INDUTY_CD", "SVC_INDUTY_CD_NM", "STOR_CO", "SIMILR_INDUTY_STOR_CO",
     "OPBIZ_RT", "OPBIZ_STOR_CO", "CLSBIZ_RT", "CLSBIZ_STOR_CO", "FRC_STOR_CO"),
    STORES.values(),
    strict=True,
))
SALES = dict(list(STORES.items())[:7], 당월_매출_금액="sales", 당월_매출_건수="transactions")
SALES_API = dict(list(STORE_API.items())[:7], THSMON_SELNG_AMT="sales", THSMON_SELNG_CO="transactions")


def csv_archive(path, encoding="cp949"):
    with ZipFile(path) as archive:
        member, = [
            name for name in archive.namelist()
            if name.lower().endswith(".csv") and not name.startswith("__MACOSX/")
        ]
        with archive.open(member) as stream:
            frame = pd.read_csv(stream, encoding=encoding, dtype="string", keep_default_na=False)
    return frame.replace(r"^\s*$", pd.NA, regex=True), member


def profile(frame, code_columns, expected_numeric):
    columns = {}
    for pos, column in enumerate(frame.columns, 1):
        values = frame[column].dropna()
        numbers = pd.to_numeric(values, errors="coerce")
        is_numeric = len(values) > 0 and numbers.notna().all()
        column_profile = {
            "position": pos,
            "observed_type": (
                "empty" if not len(values) else
                "integer tokens" if is_numeric and values.str.fullmatch(r"[-+]?\d+").all() else
                "numeric tokens" if is_numeric else "string"
            ),
            "proposed_type": (
                "TEXT" if column in code_columns else
                "BIGINT/NUMERIC" if column in expected_numeric and is_numeric else "TEXT"
            ),
            "nulls": int(frame[column].isna().sum()),
            "null_pct": round(100 * frame[column].isna().mean(), 6),
            "distinct_nonnull": int(values.nunique()),
            "minimum": numbers.min().item() if is_numeric else None,
            "maximum": numbers.max().item() if is_numeric else None,
            "negative_count": int(numbers.lt(0).sum()) if column in expected_numeric else None,
            "lengths": sorted(values.str.len().unique().tolist()) if column in code_columns else None,
        }
        columns[column] = column_profile
    return {
        "rows": len(frame),
        "column_count": len(frame.columns),
        "exact_duplicate_excess_rows": int(frame.duplicated().sum()),
        "columns": columns,
    }


def summarize_keys(frame, key):
    return {
        "columns": key,
        "missing_key_rows": int(frame[key].isna().any(axis=1).sum()),
        "duplicate_key_rows": int(frame.duplicated(key, keep=False).sum()),
        "duplicate_key_excess_rows": int(frame.duplicated(key).sum()),
    }


def read_dbf(data, encoding):
    count, header_size, record_size = struct.unpack_from("<IHH", data, 4)
    fields = []
    column_offset = 1
    for descriptor in range(32, header_size - 1, 32):
        name = data[descriptor:descriptor + 11].split(b"\0")[0].decode("ascii")
        width = data[descriptor + 16]
        fields.append({
            "name": name,
            "type": chr(data[descriptor + 11]),
            "width": width,
            "decimals": data[descriptor + 17],
            "offset": column_offset,
        })
        column_offset += width
    if column_offset != record_size or len(data) < header_size + count * record_size:
        raise ValueError("DBF record bounds or descriptor widths do not match")
    records = []
    deleted = 0
    for index in range(count):
        start = header_size + index * record_size
        if data[start:start + 1] == b"*":
            deleted += 1
            continue
        attributes = {
            field["name"]: data[start + field["offset"]:start + field["offset"] + field["width"]]
            .decode(encoding).strip()
            for field in fields
        }
        records.append(attributes)
    return pd.DataFrame(records, dtype="string").replace("", pd.NA), fields, count, deleted


def shape_structure(data, index):
    file_code = struct.unpack_from(">I", data)[0]
    size_words = struct.unpack_from(">I", data, 24)[0]
    version, declared_type = struct.unpack_from("<II", data, 28)
    if file_code != 9994 or size_words * 2 != len(data):
        raise ValueError("SHP header size or file code does not match")
    if len(index) < 100 or (len(index) - 100) % 8:
        raise ValueError("SHX directory ends inside a record")
    position = 100
    index_records = list(struct.iter_unpack(">II", index[100:]))
    record_types = Counter()
    multipart = 0
    bad_records = 0
    rings = 0
    num_features = 0
    while position < len(data):
        record_number, words = struct.unpack_from(">II", data, position)
        start = position + 8
        end = start + words * 2
        if words < 2 or end > len(data) or record_number != num_features + 1:
            raise ValueError("Invalid SHP record bounds or number")
        if num_features >= len(index_records) or index_records[num_features] != (position // 2, words):
            raise ValueError("SHP and SHX record directories differ")
        shape_type, = struct.unpack_from("<I", data, start)
        record_types[shape_type] += 1
        if shape_type == 5:
            part_count, point_count = struct.unpack_from("<II", data, start + 36)
            part_start = start + 44
            point_start = part_start + 4 * part_count
            if not part_count or point_start + 16 * point_count != end:
                raise ValueError("Invalid polygon part or vertex bounds")
            offsets = list(struct.unpack_from(f"<{part_count}I", data, part_start))
            points = list(struct.iter_unpack("<dd", data[point_start:end]))
            rings += part_count
            multipart += part_count > 1
            ends = [*offsets[1:], point_count]
            if offsets[0] != 0 or any(b - a < 4 for a, b in zip(offsets, ends, strict=True)):
                bad_records += 1
            elif any(not math.isfinite(x) or not math.isfinite(y) for x, y in points):
                bad_records += 1
            elif any(
                points[a] != points[b - 1] or len(set(points[a:b - 1])) < 3
                for a, b in zip(offsets, ends, strict=True)
            ):
                bad_records += 1
        num_features += 1
        position = end
    if len(index_records) != num_features:
        raise ValueError("SHP/SHX counts differ")
    return {
        "version": version,
        "declared_shape_type": declared_type,
        "record_types": dict(record_types),
        "records": num_features,
        "rings": rings,
        "records_with_multiple_rings": multipart,
        "invalid_polygon_structure_records": bad_records,
        "bbox_xy_metres": list(struct.unpack_from("<dddd", data, 36)),
        "topology_test": "PENDING (requires a geometry engine)",
    }


def boundary(path, key):
    with ZipFile(path) as archive:
        names = {Path(name).suffix.lower(): name for name in archive.namelist()}
        encoding = archive.read(names[".cpg"]).decode("ascii").strip()
        frame, fields, count, deleted = read_dbf(archive.read(names[".dbf"]), encoding)
        geometry = shape_structure(archive.read(names[".shp"]), archive.read(names[".shx"]))
        projection = archive.read(names[".prj"]).decode("ascii").strip()
        member_names = [
            info.filename if info.flag_bits & 2048 else info.filename.encode("cp437").decode("cp949")
            for info in archive.infolist()
        ]
    if count != geometry["records"]:
        raise ValueError("DBF and SHP counts differ")
    code_columns = [field for field in frame if field.endswith("_CD") or field == key]
    result = profile(frame, code_columns, ["XCNTS_VALU", "YDNTS_VALU", "RELM_AR"])
    result.update({
        "members": member_names,
        "dbf_encoding": encoding,
        "dbf_descriptor_fields": fields,
        "dbf_deleted_records": deleted,
        "projection_wkt": projection,
        "epsg": 5181,  # provider metadata and PRJ projection parameters
        "geometry": geometry,
        "candidate_key": summarize_keys(frame, [key]),
    })
    return frame, result


def rename_stores(frame):
    first = frame.columns[0]
    if first == "stdr_yyqu_cd":
        return frame.rename(columns={key.lower(): value for key, value in STORE_API.items()})
    if first == "STDR_YYQU_CD":
        return frame.rename(columns=STORE_API)
    return frame.rename(columns=STORES)


def store_checks(stores):
    quantities = stores[["stores", "all_stores", "franchises", "opens", "closes",
                         "open_rate", "close_rate"]].apply(pd.to_numeric)
    positive = quantities.all_stores.gt(0)
    summary = {
        "store_plus_franchise_mismatch": int(
            quantities.stores.add(quantities.franchises).ne(quantities.all_stores).sum()
        ),
        "zero_denominator_rows": int(quantities.all_stores.eq(0).sum()),
        "sums_by_metric_are_store_quarter_occurrences": {
            key: int(quantities[key].sum()) for key in ("stores", "all_stores", "opens", "closes")
        },
    }
    for event, rate in (("opens", "open_rate"), ("closes", "close_rate")):
        eligible = quantities.loc[positive].dropna(subset=[event, rate])
        delta = (eligible[event].div(eligible.all_stores).mul(100) - eligible[rate]).abs()
        summary[f"{rate}_formula_eligible"] = len(eligible)
        summary[f"{rate}_formula_within_0_5_percentage_point"] = int(delta.le(0.5000001).sum())
        summary[f"{rate}_formula_over_1_percentage_point"] = int(delta.gt(1.0000001).sum())
    return summary


def join(left, right, key, left_measure=None, right_measure=None):
    left_cols = key + ([left_measure] if left_measure else [])
    right_cols = key + ([right_measure] if right_measure else [])
    left = left[left_cols].copy()
    right = right[right_cols].copy()
    left_valid = left[key].notna().all(axis=1)
    right_valid = right[key].notna().all(axis=1)
    lhs = left.loc[left_valid].assign(left_row=lambda frame: frame.index)
    rhs = right.loc[right_valid].assign(right_row=lambda frame: frame.index)
    events = lhs.merge(rhs, on=key, how="outer", indicator=True)
    both = events.loc[events._merge.eq("both")]
    counts = events._merge.value_counts()
    left_matches = both.left_row.nunique()
    right_matches = both.right_row.nunique()
    outcome = {
        "key": key,
        "left_rows": len(left),
        "right_rows": len(right),
        "left_null_key_rows_quarantined": int((~left_valid).sum()),
        "right_null_key_rows_quarantined": int((~right_valid).sum()),
        "left_duplicate_key_rows": summarize_keys(lhs, key)["duplicate_key_rows"],
        "right_duplicate_key_rows": summarize_keys(rhs, key)["duplicate_key_rows"],
        "left_matched": left_matches,
        "right_matched": right_matches,
        "left_missed": len(left) - left_matches,
        "right_missed": len(right) - right_matches,
        "left_match_pct": round(100 * left_matches / len(left), 6),
        "right_match_pct": round(100 * right_matches / len(right), 6),
        "inner_rows": len(both),
        "outer_rows": len(events),
        "left_only_rows": int(counts.get("left_only", 0)),
        "right_only_rows": int(counts.get("right_only", 0)),
        "left_fan_out_extra_rows": len(both) - left_matches,
        "right_fan_out_extra_rows": len(both) - right_matches,
    }
    for measure in (left_measure, right_measure):
        if measure:
            original = left[measure] if measure in left else right[measure]
            outcome[f"{measure}_pre_join_sum"] = int(pd.to_numeric(original).sum())
            outcome[f"{measure}_post_outer_join_sum"] = int(pd.to_numeric(events[measure]).sum())
            outcome[f"{measure}_inner_sum"] = int(pd.to_numeric(both[measure]).sum())
    return outcome


def grain(frame, key):
    details = summarize_keys(frame, key)
    for name in ("quarter", "area", "industry", "type"):
        if name in frame:
            values = frame[name].dropna()
            details[f"{name}_count"] = int(values.nunique())
            details[f"{name}_lengths"] = sorted(values.str.len().unique().tolist())
            if name in ("quarter", "type"):
                details[f"{name}_codes"] = sorted(values.unique().tolist())
    return details


def read_xml(path):
    element = ET.parse(path).getroot()
    frame = pd.DataFrame(
        [{child.tag: child.text for child in row} for row in element.findall("row")],
        dtype="string",
    )
    if element.findtext("./RESULT/CODE") != "INFO-000" or frame.empty:
        raise ValueError(f"Expected a successful Seoul API sample in {path.name}")
    return frame, int(element.findtext("list_total_count"))


def profile_table(frame, renaming):
    code_columns = {key for key, value in renaming.items() if value in AREA_KEY + ["type", "status"]}
    name_columns = {key for key, value in renaming.items() if value.endswith("_name")}
    measures = set(frame.columns) - code_columns - name_columns
    return profile(frame, code_columns, measures)


def industry_coverage(sales, stores):
    combined = sales[AREA_KEY + ["sales"]].merge(stores, on=AREA_KEY, how="outer", validate="one_to_one")
    totals = ["all_stores", "stores", "opens", "closes"]
    combined[totals] = combined[totals].apply(pd.to_numeric)
    fourth = combined.quarter.str.endswith("4")
    panel = combined.loc[fourth].groupby("industry").agg(
        q4_all_store_occurrences=("all_stores", "sum"),
        q4_general_store_occurrences=("stores", "sum"),
    )
    stats = combined.groupby("industry").agg(
        industry_name=("industry_name", "first"),
        area_count=("area", "nunique"),
        quarter_count=("quarter", "nunique"),
        union_rows=("industry", "size"),
        store_rows=("all_stores", "count"),
        sales_nonnull=("sales", "count"),
        opened=("opens", "sum"),
        closed=("closes", "sum"),
    )
    matched = combined.loc[combined.sales.notna() & combined.all_stores.notna()]
    stats["paired_rows"] = matched.groupby("industry").size()
    stats["store_area_count"] = combined.loc[combined.all_stores.notna()].groupby("industry").area.nunique()
    stats["sales_area_count"] = combined.loc[combined.sales.notna()].groupby("industry").area.nunique()
    stats["fully_paired_4q_areas"] = (
        matched.groupby(["industry", "area"]).quarter.nunique().eq(4).groupby("industry").sum()
    )
    stats = stats.join(panel).fillna(0)
    for column in ("paired_rows", "store_area_count", "sales_area_count", "fully_paired_4q_areas"):
        stats[column] = stats[column].astype(int)
    rates = stats.paired_rows.div(stats.store_rows.where(stats.store_rows.gt(0))).mul(100).round(6)
    stats["sales_availability_among_store_pct"] = rates.astype(object).where(rates.notna(), None)
    return stats.reset_index().to_dict(orient="records")


def inspect_sources():
    results = {"boundaries": {}, "csv": {}, "api": {}, "joins": {},
               "area_schema_drift": {}, "industry_coverage_area": {}, "admin_code_checks": {}}
    boundary_codes = {}
    for source_id, scope, key in (
        ("S-AREA", "area", "TRDAR_CD"),
        ("S-DONG", "admin-dong", "ADSTRD_CD"),
        ("S-GU", "gu", "SIGNGU_CD"),
        ("S-SEOUL", "seoul", "MEGA_CD"),
    ):
        file_name = f"commercial-{scope}-boundary.zip"
        frame, result = boundary(RAW / file_name, key)
        results["boundaries"][source_id] = dict(result, file=file_name)
        boundary_codes[scope] = frame

    area_tables = {}
    for year in YEARS:
        sales_name = f"estimated-sales-seoul-commercial-area-{year}.zip"
        stores_name = f"stores-seoul-commercial-area-{year}.zip"
        raw_sales, sales_member = csv_archive(RAW / sales_name)
        raw_stores, stores_member = csv_archive(RAW / stores_name)
        sales = raw_sales.rename(columns=SALES)
        stores = rename_stores(raw_stores)
        sales_key_mapping = SALES
        stores_key_mapping = (
            {key.lower(): value for key, value in STORE_API.items()}
            if raw_stores.columns[0] == "stdr_yyqu_cd" else STORES
        )
        results["csv"][sales_name] = dict(
            profile_table(raw_sales, sales_key_mapping), source_id="C-SALES-AREA", member=sales_member,
            encoding="cp949", grain=grain(sales, AREA_KEY),
        )
        results["csv"][stores_name] = dict(
            profile_table(raw_stores, stores_key_mapping), source_id="C-STORES-AREA", member=stores_member,
            encoding="cp949", grain=grain(stores, AREA_KEY), store_check=store_checks(stores),
        )
        results["joins"][f"J05_{year}"] = join(sales, stores, AREA_KEY, "sales", "all_stores")
        results["industry_coverage_area"][year] = industry_coverage(sales, stores)
        area_boundary = boundary_codes["area"].rename(columns={"TRDAR_CD": "area"})
        results["joins"][f"J08_sales_{year}"] = join(sales, area_boundary, ["area"], "sales")
        results["joins"][f"J08_stores_{year}"] = join(stores, area_boundary, ["area"], "all_stores")
        area_tables[year] = (sales, stores)
        del raw_sales, raw_stores

    for measure_index, source in enumerate(("C-SALES-AREA", "C-STORES-AREA")):
        prior = area_tables[YEARS[0]][measure_index]
        for year in YEARS[1:]:
            following = area_tables[year][measure_index]
            info = {}
            for column in ("area", "industry"):
                before = set(prior[column].dropna())
                after = set(following[column].dropna())
                info[column] = {
                    "before": len(before), "after": len(after), "shared": len(before & after),
                    "removed": sorted(before - after), "added": sorted(after - before),
                }
            results["area_schema_drift"][f"{source}_{year}"] = info
            prior = following

    api = {}
    for path in sorted(RAW.glob("*.xml")):
        path_prefixes = {
            "commercial-change-area-": "C-CHANGE-AREA",
            "commercial-change-dong-": "C-CHANGE-DONG",
            "estimated-sales-seoul-commercial-area-": "C-SALES-AREA",
            "stores-seoul-commercial-area-": "C-STORES-AREA",
            "estimated-sales-seoul-admin-dong-": "C-SALES-DONG",
            "stores-seoul-admin-dong-": "C-STORES-DONG",
        }
        source = next((sid for prefix, sid in path_prefixes.items() if path.name.startswith(prefix)), None)
        if source is None:
            continue
        raw, full_count = read_xml(path)
        change_mapping = {
            "STDR_YYQU_CD": "quarter", "TRDAR_SE_CD": "type", "TRDAR_CD": "area",
            "TRDAR_CD_NM": "area_name", "TRDAR_SE_CD_NM": "type_name",
            "TRDAR_CHNGE_IX": "status", "TRDAR_CHNGE_IX_NM": "status_name",
            "ADSTRD_CD": "area", "ADSTRD_CD_NM": "area_name",
        }
        renaming = (
            change_mapping if source.startswith("C-CHANGE") else
            SALES_API if source.startswith("C-SALES") else STORE_API
        )
        if not source.endswith("-AREA"):
            renaming = {**renaming, "ADSTRD_CD": "area", "ADSTRD_CD_NM": "area_name"}
        row = raw.rename(columns=renaming)
        periods = sorted(row.quarter.unique().tolist())
        api[path.name] = row
        results["api"][path.name] = dict(
            profile_table(raw, renaming),
            source_id=source,
            api_response_total_count=full_count,
            grain=grain(row, CHANGE_KEY if source.startswith("C-CHANGE") else AREA_KEY),
            observed_status_codes=sorted(row.status.unique().tolist()) if "status" in row else None,
        )
        if source == "C-CHANGE-AREA":
            year = int(periods[0][:4])
            if year in area_tables:
                for scope, table, measure in zip(("sales", "stores"), area_tables[year],
                                                 ("sales", "all_stores"), strict=True):
                    subset = table.loc[table.quarter.isin(periods)]
                    results["joins"][f"J06_{scope}_{periods[0]}"] = join(subset, row, CHANGE_KEY, measure)

    q2_sales = api.get("estimated-sales-seoul-commercial-area-2026q2.xml")
    q2_stores = api.get("stores-seoul-commercial-area-2026q2.xml")
    q2_change = api.get("commercial-change-area-2026q2.xml")
    if q2_sales is not None and q2_stores is not None and q2_change is not None:
        results["joins"]["J05_2026Q2_sample"] = join(q2_sales, q2_stores, AREA_KEY, "sales", "all_stores")
        results["joins"]["J06_sales_20262_sample"] = join(q2_sales, q2_change, CHANGE_KEY, "sales")
        results["joins"]["J06_stores_20262_sample"] = join(q2_stores, q2_change, CHANGE_KEY, "all_stores")
        for kind, sample, measure in (("sales", q2_sales, "sales"), ("stores", q2_stores, "all_stores")):
            results["joins"][f"J08_{kind}_20262_sample"] = join(sample, area_boundary, ["area"], measure)

        filtered_change_stores = api.get("stores-seoul-commercial-area-2026q2-area-3110008.xml")
        filtered_sales_stores = api.get("stores-seoul-commercial-area-2026q2-area-3130167.xml")
        if filtered_change_stores is not None:
            results["joins"]["J06_stores_20262_aligned"] = join(
                filtered_change_stores, q2_change, CHANGE_KEY, "all_stores"
            )
        if filtered_sales_stores is not None:
            selected_sales = q2_sales.loc[q2_sales.area.eq("3130167")]
            results["joins"]["J05_2026Q2_aligned"] = join(
                selected_sales, filtered_sales_stores, AREA_KEY, "sales", "all_stores"
            )

    admin_boundary = boundary_codes["admin-dong"].rename(columns={"ADSTRD_CD": "dong"})
    for kind in ("sales", "stores"):
        name = {
            "sales": "estimated-sales-seoul-admin-dong-2025.zip",
            "stores": "stores-seoul-admin-dong-2025.zip",
        }[kind]
        source, _ = csv_archive(RAW.parent / name)
        codes = source[["행정동_코드"]].drop_duplicates().rename(columns={"행정동_코드": "dong"})
        results["joins"][f"J07_commercial_{kind}_2025"] = join(codes, admin_boundary, ["dong"])
    for code in ("11230515", "11230533", "11680675", "11740525", "11740526"):
        results["admin_code_checks"][code] = admin_boundary.loc[
            admin_boundary.dong.eq(code), "ADSTRD_NM"
        ].tolist()
    results["admin_code_checks"]["name_candidates"] = admin_boundary.loc[
        admin_boundary.ADSTRD_NM.isin(["용신동", "일원2동", "개포3동", "상일동", "상일제1동", "상일제2동"]),
        ["dong", "ADSTRD_NM"],
    ].to_dict(orient="records")
    return results


if __name__ == "__main__":
    results = inspect_sources()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{OUTPUT.relative_to(ROOT)}: {len(results['joins'])} join checks")
