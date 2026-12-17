"""Compare five commercial industries without changing the M01 product scope."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from loconomy_etl.normalize import (
    SALE_COLUMNS,
    STORE_COLUMNS,
    field,
    number,
    parse_quarter,
    source_csv,
)
from loconomy_etl.source_index import hash_file
from task_009_eda_five_render import render

INDUSTRIES = {
    "CS100001": "한식",
    "CS200028": "미용실",
    "CS100010": "커피·음료",
    "CS300001": "슈퍼마켓",
    "CS100008": "분식",
}
YEARS = (2021, 2022, 2023, 2024)
SOURCES = {"C-SALES-DONG": "sales", "C-STORES-DONG": "stores"}


def summarize_quarter(sales, stores, q):
    universe = set()
    measures = defaultdict(dict)
    for name, values in (("sales", sales), ("stores", stores)):
        for (dong, quarter, industry), val in values.items():
            if quarter == q and industry in INDUSTRIES:
                measures[industry, name][dong] = val
                universe.add(dong)
    observed = {k: {d for d, v in x.items() if v is not None} for k, x in measures.items()}
    common = set(universe)
    for k in INDUSTRIES:
        for m in SOURCES.values():
            common.intersection_update(observed.get((k, m), set()))
    out = {}
    for k in INDUSTRIES:
        out[k] = {}
        for name in SOURCES.values():
            v = measures[k, name]
            valid = observed.get((k, name), set())
            out[k][name] = {
                "observed": len(valid),
                "zero": sum(x == 0 for x in v.values()),
                "missing": len(universe) - len(valid),
                "explicit_null": sum(x is None for x in v.values()),
                "total_all": sum(v[d] for d in valid) if valid else None,
                "total_common": sum(v[d] for d in common) if common else None,
            }
    return {
        "quarter": f"{q // 4}Q{q % 4 + 1}",
        "denominator": len(universe),
        "common": len(common),
        "industries": out,
    }


def extract(raw, repo):
    loc = repo / "data/manifests/task-008-seoul-commercial-index.json"
    index = json.loads(loc.read_text(encoding="utf-8"))
    selected = {
        (s["source"], int(s["start"][:4])): s
        for s in index["inputs"]
        if s["source"] in SOURCES and int(s["start"][:4]) in YEARS
    }
    assert len(selected) == len(SOURCES) * len(YEARS)
    codebook = repo / "data/profiling/industry-codebook.csv"
    with codebook.open(encoding="utf-8-sig", newline="") as f:
        book = {
            (code, source, year): label
            for code, label, source, year in list(csv.reader(f))[1:]
            if year in tuple(map(str, YEARS))
        }
    panels = {"sales": {}, "stores": {}}
    input_rows = {}
    for (source, year), spec in sorted(selected.items()):
        name = SOURCES[source]
        path = raw / spec["path"]
        if hash_file(path) != spec["sha256"]:
            raise ValueError("checksum mismatch")
        aliases = (
            SALE_COLUMNS["estimated_sales_krw"] if name == "sales" else STORE_COLUMNS["store_count"]
        )
        with source_csv(path, source, spec["encoding"]) as (_, stream):
            n = 0
            for entry in stream:
                n += 1
                code = field(entry, "서비스_업종_코드", "SVC_INDUTY_CD")
                if code not in INDUSTRIES:
                    continue
                label = field(
                    entry, "서비스_업종_코드_명", "서비스_업종_코드명", "SVC_INDUTY_CD_NM"
                )
                expected = book[code, source, str(year)]
                if label and label.replace(" ", "") != expected.replace(" ", ""):
                    raise ValueError("industry code and label differ")
                dong = field(entry, "행정동_코드", "ADSTRD_CD")
                period = parse_quarter(field(entry, "기준_년분기_코드", "STDR_YYQU_CD"))
                quarter = int(period[:4]) * 4 + int(period[-1]) - 1
                if quarter // 4 != year or len(dong) != 8 or not dong.isdigit():
                    raise ValueError("invalid raw Seoul quarter/key")
                grain = (dong, quarter, code)
                if grain in panels[name]:
                    raise ValueError("duplicate dong/quarter/industry")
                panels[name][grain] = number(field(entry, *aliases), integer=True)
        if n != spec["expected_rows"]:
            raise ValueError("source completeness check failed")
        input_rows[source + "/" + str(year)] = n
    return panels, input_rows


def summary(rows, codes):
    result = {}
    for phase, ctx in (("2021–23", rows[:12]), ("2024", rows[12:])):
        denom = sum(x["denominator"] for x in ctx)
        common = sum(x["common"] for x in ctx)
        measures = {}
        for k in codes:
            by_type = {}
            for name in SOURCES.values():
                series = [x["industries"][k][name] for x in ctx]
                n = sum(x["observed"] for x in series)
                total_full = sum(x["total_all"] for x in series if x["total_all"] is not None)
                total_common = sum(
                    x["total_common"] for x in series if x["total_common"] is not None
                )
                by_type[name] = {
                    "observed": n,
                    "coverage": n / denom if denom else None,
                    "common_share_of_observed_keys": common / n if n else None,
                    "common_share_of_observed_value": total_common / total_full
                    if total_full
                    else None,
                    "explicit_null": sum(x["explicit_null"] for x in series),
                    "zero": sum(x["zero"] for x in series),
                }
            measures[k] = by_type
        result[phase] = {
            "union": denom,
            "common": common,
            "common_share": common / denom if denom else None,
            "industry": measures,
        }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.exists() or a.out.resolve().is_relative_to(a.raw.resolve()):
        raise ValueError("choose a new output folder outside Raw")
    panels, inputs = extract(a.raw, Path.cwd())
    observations = [
        summarize_quarter(panels["sales"], panels["stores"], q) for q in range(2021 * 4, 2025 * 4)
    ]
    report = {
        "years": list(YEARS),
        "holdout_opened": False,
        "model_run": False,
        "industries": INDUSTRIES,
        "verified_sources": len(inputs),
        "input_rows": inputs,
        "quarters": observations,
        "periods": summary(observations, INDUSTRIES),
    }
    a.out.mkdir(parents=True)
    (a.out / "loconomy-eda-5-industries.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (a.out / "loconomy-eda-5-industries.html").write_text(
        render(report),
        encoding="utf-8",
        newline="\n",
    )
    print(f"{len(inputs)} matched source hashes; {len(observations)} quarters; no holdout")


if __name__ == "__main__":
    main()
