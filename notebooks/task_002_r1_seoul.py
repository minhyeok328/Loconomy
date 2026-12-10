"""Compare the bounded Seoul public samples with the annual file coverage."""

from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, build_opener
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
LEGACY = RAW / "task-002"
FOLLOWUP = RAW / "task-002-r1"
BASE_MANIFEST = ROOT / "data/manifests/task-002-commercial-downloads.json"
FOLLOWUP_MANIFEST = ROOT / "data/manifests/task-002-r1-seoul.json"
PROFILE = ROOT / "data/profiling/task-002-r1-seoul.json"
KST = timezone(timedelta(hours=9))
API_BASE = "http://openapi.seoul.go.kr:8088/sample/xml"
OFFICIAL = {
    "C-SALES-DONG": ("OA-22175", "VwsmAdstrdSelngW"),
    "C-STORES-DONG": ("OA-22172", "VwsmAdstrdStorW"),
    "C-CHANGE-DONG": ("OA-15575", "VwsmAdstrdIxQq"),
    "C-SALES-AREA": ("OA-15572", "VwsmTrdarSelngQq"),
    "C-STORES-AREA": ("OA-15577", "VwsmTrdarStorQq"),
    "C-CHANGE-AREA": ("OA-15576", "VwsmTrdarIxQq"),
}
CSV_STEMS = {
    "C-SALES-DONG": "estimated-sales-seoul-admin-dong",
    "C-STORES-DONG": "stores-seoul-admin-dong",
    "C-SALES-AREA": "estimated-sales-seoul-commercial-area",
    "C-STORES-AREA": "stores-seoul-commercial-area",
}
CSV_COLUMNS = {
    "기준_년분기_코드": "quarter",
    "기준_년분기": "quarter",
    "stdr_yyqu_cd": "quarter",
    "행정동_코드": "region",
    "상권_코드": "region",
    "adstrd_cd": "region",
    "trdar_cd": "region",
    "서비스_업종_코드": "industry",
    "svc_induty_cd": "industry",
    "당월_매출_금액": "sales_krw",
    "유사_업종_점포_수": "all_stores",
    "similr_induty_stor_co": "all_stores",
}
KEY = ["quarter", "region", "industry"]
YEARS = range(2021, 2026)
HISTORICAL = tuple(f"{year}{quarter}" for year in YEARS for quarter in range(1, 5))
REQUESTED = ("20261", "20262", "20263")


class DisableRedirects(HTTPRedirectHandler):
    """Keep requests on the explicitly configured public endpoint."""

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_payload(payload):
    root = ET.fromstring(payload)
    return (
        root.findtext("./RESULT/CODE") or root.findtext("./CODE"),
        root.findtext("list_total_count"),
        [{child.tag: child.text for child in row} for row in root.findall("row")],
    )


def public_targets():
    """Limit calls to missing change periods and recent or matched control quarters."""
    for source in OFFICIAL:
        if source == "C-CHANGE-DONG":
            continue  # Official Open API has no quarter parameter for this service.
        if source == "C-CHANGE-AREA":
            quarters = (*[q for q in HISTORICAL if q not in {"20211", "20241", "20254"}],
                        "20261", "20263")
        elif source.endswith("-AREA"):
            quarters = ("20224", "20234", "20261", "20263")
        else:
            quarters = ("20224", "20234", "20261", "20263")
        for quarter in quarters:
            yield source, quarter


def fetch_public(manifest):
    opener = build_opener(DisableRedirects())
    FOLLOWUP.mkdir(parents=True, exist_ok=True)
    for source, quarter in public_targets():
        dataset_id, service = OFFICIAL[source]
        url = f"{API_BASE}/{service}/1/5/{quarter}"
        target = FOLLOWUP / f"seoul-{source.lower()}-{quarter}.xml"
        tracked = any(item["path"] == target.relative_to(ROOT).as_posix() for item in manifest["files"])
        if tracked or target.exists():
            continue
        examined = datetime.now(KST).isoformat(timespec="seconds")
        diagnostic = {
            "source_id": source, "quarter": quarter, "checked_at": examined,
            "url": url, "request_start": 1, "request_end": 5,
        }
        try:
            with opener.open(url, timeout=8) as response:
                payload = response.read(100_001)
            if len(payload) > 100_000:
                raise ValueError("public_sample_size_exceeded")
            status, count, rows = read_payload(payload)
        except (URLError, ET.ParseError, ValueError, TimeoutError) as exc:
            manifest.setdefault("request_failures", []).append(
                dict(diagnostic, result=type(exc).__name__)
            )
            continue
        finally:
            time.sleep(0.2)
        if status not in {"INFO-000", "INFO-200"} or len(rows) > 5:
            manifest.setdefault("request_failures", []).append(
                dict(diagnostic, result=status, returned_rows=len(rows))
            )
            continue
        with target.open("xb") as file:
            file.write(payload)
        manifest["files"].append({
            "source_id": source,
            "dataset_id": dataset_id,
            "path": target.relative_to(ROOT).as_posix(),
            "official_url": (
                f"https://data.seoul.go.kr/dataList/openApiView.do?infId={dataset_id}&srvType=A"
            ),
            "request": {
                "method": "GET", "url": url,
                "parameters": {"type": "xml", "service": service, "start_index": 1,
                               "end_index": 5, "quarter": quarter},
            },
            "collected_at": datetime.now(KST).isoformat(timespec="seconds"),
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "result_code": status,
            "returned_rows": len(rows),
            "provider_reported_total_count": int(count) if count else None,
            "observed_quarters": sorted({row["STDR_YYQU_CD"] for row in rows}),
            "published_at": None,
        })
        write_json(FOLLOWUP_MANIFEST, manifest)


def annual_path(source, year):
    stem = CSV_STEMS[source]
    root = RAW if source.endswith("-DONG") else FOLLOWUP if year in (2022, 2023) else LEGACY
    return root / f"{stem}-{year}.zip"


def profile_annual():
    annual = {}
    key_tables = {}
    for source in CSV_STEMS:
        for year in YEARS:
            path = annual_path(source, year)
            # Keep the on-disk header. Load key columns and one metric to compare releases.
            with ZipFile(path) as archive:
                member, = [name for name in archive.namelist()
                           if name.lower().endswith(".csv") and not name.startswith("__MACOSX/")]
                with archive.open(member) as stream:
                    columns = pd.read_csv(stream, encoding="cp949", nrows=0).columns.tolist()
                with archive.open(member) as stream:
                    by_key = pd.read_csv(
                        stream, encoding="cp949", dtype="string",
                        usecols=[column for column in columns if column in CSV_COLUMNS],
                        keep_default_na=False,
                    ).rename(columns=CSV_COLUMNS).replace(r"^\s*$", pd.NA, regex=True)
            metric = "sales_krw" if source.startswith("C-SALES") else "all_stores"
            by_key = by_key[[*KEY, metric]]
            per_period = {}
            for quarter, rows in by_key.groupby("quarter", dropna=False):
                per_period[str(quarter)] = {
                    "rows": len(rows),
                    "regions": int(rows.region.nunique()),
                    "industries": int(rows.industry.nunique()),
                    "key_null_rows": int(rows[KEY].isna().any(axis=1).sum()),
                    "duplicate_key_rows": int(rows.duplicated(KEY, keep=False).sum()),
                    "min_industries_per_region": int(rows.groupby("region").industry.nunique().min()),
                    "max_industries_per_region": int(rows.groupby("region").industry.nunique().max()),
                }
            annual.setdefault(source, {})[year] = {
                "path": path.relative_to(ROOT).as_posix(),
                "member": member, "rows": len(by_key), "columns": columns,
                "periods": per_period,
            }
            key_tables[source, year] = by_key
    return annual, key_tables


def field_type(text):
    if text is None or not text.strip():
        return "null"
    if re.fullmatch(r"[+-]?\d+", text):
        return "integer token"
    if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)", text):
        return "decimal token"
    return "text"


def release_comparison(source, quarter, area_field, rows, key_tables):
    if not rows or not quarter or source not in CSV_STEMS:
        return None
    annual = key_tables.get((source, int(quarter[:4])))
    if annual is None:
        return None
    metric = "sales_krw" if source.startswith("C-SALES") else "all_stores"
    raw_metric = "THSMON_SELNG_AMT" if metric == "sales_krw" else "SIMILR_INDUTY_STOR_CO"
    sample = pd.DataFrame(rows).rename(columns={
        "STDR_YYQU_CD": "quarter", area_field: "region",
        "SVC_INDUTY_CD": "industry", raw_metric: "api_value",
    })[[*KEY, "api_value"]]
    matching = sample.merge(annual, on=KEY, how="left", validate="one_to_one", indicator=True)
    match = matching.loc[matching._merge.eq("both")]
    equal = pd.to_numeric(match.api_value).eq(pd.to_numeric(match[metric]))
    return {
        "api_sample_rows": len(sample), "matched_keys": len(match), "metric": metric,
        "matched_equal_metric_values": int(equal.sum()), "matched_different_metric_values": int((~equal).sum()),
    }


def profile_xml(manifests, annual, key_tables):
    observations = {}
    for manifest in manifests:
        for item in manifest["files"]:
            if not item["path"].endswith(".xml"):
                continue
            source = item["source_id"]
            if source not in OFFICIAL:
                continue
            status, count, rows = read_payload((ROOT / item["path"]).read_bytes())
            quarter = item["request"]["parameters"].get("quarter")
            area_code = item["request"]["parameters"].get("area_code")
            area_field = "TRDAR_CD" if source.endswith("-AREA") else "ADSTRD_CD"
            columns = list(dict.fromkeys(field for row in rows for field in row))
            keeps_industry = "SVC_INDUTY_CD" in columns
            keys = ["STDR_YYQU_CD", area_field] + (["SVC_INDUTY_CD"] if keeps_industry else [])
            tuple_keys = [tuple(row.get(field) for field in keys) for row in rows]
            first_expected = annual.get(source, {}).get(int(quarter[:4]), {}) if quarter else {}
            observed = first_expected.get("periods", {}).get(quarter, {}).get("rows")
            observations[item["path"]] = {
                "source_id": source, "requested_quarter": quarter, "filtered_area": area_code,
                "observed_quarters": sorted({row["STDR_YYQU_CD"] for row in rows}),
                "result_code": status, "rows": len(rows), "columns": columns,
                "observed_tokens": {field: sorted({field_type(row.get(field)) for row in rows})
                                    for field in columns},
                "candidate_key": keys if rows else [],
                "duplicate_key_excess_rows": len(tuple_keys) - len(set(tuple_keys)),
                "region_codes_in_sample": len({row.get(area_field) for row in rows}),
                "industry_codes_in_sample": len({row.get("SVC_INDUTY_CD") for row in rows})
                if keeps_industry else None,
                "provider_reported_total_count": int(count) if count else None,
                "annual_file_same_period_rows": observed if not area_code else None,
                "api_to_annual_file_sample_comparison": release_comparison(
                    source, quarter, area_field, rows, key_tables
                ),
            }
    return observations


def profile_joins(key_tables):
    joins = {}
    for region in ("DONG", "AREA"):
        for year in YEARS:
            sales = key_tables[f"C-SALES-{region}", year]
            stores = key_tables[f"C-STORES-{region}", year]
            result = sales.merge(
                stores, on=KEY, how="outer",
                validate="one_to_one", indicator=True,
            )
            joins[f"{region}-{year}"] = {
                str(quarter): {str(status): int(count) for status, count in part._merge.value_counts().items()}
                for quarter, part in result.groupby("quarter")
            }
    return joins


def profile_public_sheet(manifest):
    sheet_items = [item for item in manifest["files"] if item["path"].endswith("sheet-first-page.txt")]
    observations = {}
    for item in sheet_items:
        raw = (ROOT / item["path"]).read_text(encoding="utf-8")
        # The portal returns an object literal. Quote its bare ASCII keys and remove
        # trailing commas outside quoted strings, then use the JSON decoder.
        tokens = re.compile(r'("(?:\\.|[^"\\])*")|(?<=[{,])\s*([A-Za-z_]\w*)\s*:|,\s*(?=[}\]])')
        strict = tokens.sub(
            lambda match: match[1] if match[1] else f'"{match[2]}":' if match[2] else "",
            raw,
        )
        response = json.loads(strict)
        frame = pd.DataFrame(response["list"])
        quarter = "STDR_YYQU_CD"
        code = "ADSTRD_CD"
        observations[item["path"]] = {
            "source_id": item["source_id"], "metadata": response["page"],
            "rows": len(frame), "columns": frame.columns.tolist(),
            "candidate_key": [quarter, code], "industry_field_present": "SVC_INDUTY_CD" in frame,
            "periods": {
                label: {
                    "rows": len(part), "region_codes": int(part[code].nunique()),
                    "key_duplicate_rows": int(part.duplicated([quarter, code], keep=False).sum()),
                }
                for label, part in frame.groupby(quarter)
            },
        }
    return observations


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-public", action="store_true", help="Use the official keyless sample route.")
    parser.add_argument("--fetch-only", action="store_true", help="Skip the local annual profiling pass.")
    args = parser.parse_args()
    manifest = json.loads(FOLLOWUP_MANIFEST.read_text(encoding="utf-8"))
    if args.fetch_public:
        fetch_public(manifest)
        write_json(FOLLOWUP_MANIFEST, manifest)
    if args.fetch_only:
        print(f"{len(manifest['files'])} manifest files recorded")
        return
    baseline = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    annual, key_tables = profile_annual()
    api = profile_xml((baseline, manifest), annual, key_tables)
    write_json(PROFILE, {
        "annual_files": annual,
        "api_samples": api,
        "public_sheet_samples": profile_public_sheet(manifest),
        "yearly_joins_with_quarter_breakdown": profile_joins(key_tables),
        "api_requested_recent_quarters": REQUESTED,
    })
    print(f"{len(annual)} annual source groups, {len(api)} official API response profiles")


if __name__ == "__main__":
    main()
