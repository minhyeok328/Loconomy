"""Read local official snapshots and reproduce TASK-002-R1 profiling."""
from decimal import Decimal, InvalidOperation
import json

import pandas as pd

from task_002_commercial import ROOT, SALES, csv_archive, rename_stores


RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "profiling"
PANEL_KEY = ["quarter", "region", "industry"]
CANDIDATES = {
    "CS100001": "한식음식점", "CS200028": "미용실", "CS100010": "커피-음료",
    "CS300001": "슈퍼마켓", "CS100008": "분식전문점",
}
DONG_KEYS = {"기준_년분기_코드": "quarter", "행정동_코드": "region",
             "서비스_업종_코드": "industry", "서비스_업종_코드_명": "industry_name"}
DONG_STORES = dict(DONG_KEYS, 점포_수="stores", 유사_업종_점포_수="all_stores",
                   프랜차이즈_점포_수="franchises", 개업_점포_수="opens", 폐업_점포_수="closes",
                   개업_율="open_rate", 폐업_률="close_rate")
STORE_METRICS = ["stores", "all_stores", "franchises", "opens", "closes", "open_rate", "close_rate"]


def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ecos_profiles():
    path = ROOT / "data" / "manifests" / "task-002-r1-ecos.json"
    if not path.is_file():
        return {}, pd.Series(dtype=float)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    prior_manifest = json.loads((path.parent / "task-002-ecos-downloads.json").read_text(encoding="utf-8"))
    prior = {}
    for evidence in prior_manifest:
        if evidence.get("response_kind") != "observations":
            continue
        old = json.loads((ROOT / evidence["path"]).read_bytes())["StatisticSearch"]["row"]
        prior.setdefault(evidence["source_id"], {}).update({row["TIME"]: row["DATA_VALUE"] for row in old})
    details = {}
    monthly_cpi = {}
    for evidence in manifest["files"]:
        body = json.loads((ROOT / evidence["path"]).read_bytes())
        rows = body["StatisticSearch"]["row"]
        series = evidence["source_id"]
        frame = pd.DataFrame(rows)
        valid_months = pd.to_datetime(frame["TIME"], format="%Y%m", errors="coerce")
        items = evidence["parameters"]["items"]
        assert frame["STAT_CODE"].eq(evidence["parameters"]["table"]).all()
        assert all(frame[f"ITEM_CODE{i}"].eq(item).all() for i, item in enumerate(items, 1))
        key = ["STAT_CODE", "ITEM_CODE1", "ITEM_CODE2", "ITEM_CODE3", "ITEM_CODE4", "TIME"]
        duplicates = int(frame.duplicated(key, keep=False).sum())
        periods = valid_months.dt.to_period("M")
        present = sorted(periods.dropna().unique())
        assert all(pd.Period("2021-01", "M") <= month <= pd.Period("2026-12", "M") for month in present)
        missing = [str(month) for month in pd.period_range("2021-01", present[-1], freq="M")
                   if month not in present]
        month_counts = periods.groupby(periods.dt.asfreq("Q")).nunique()
        decimal_errors = 0
        numeric_values = []
        for token in frame["DATA_VALUE"]:
            try:
                value = Decimal(token)
                if not value.is_finite():
                    raise InvalidOperation()
                numeric_values.append(value)
            except (InvalidOperation, TypeError):
                numeric_values.append(None)
                decimal_errors += 1
        if series == "E-CPI" and not (duplicates or decimal_errors or periods.isna().any()):
            monthly_cpi = {month: float(value) for month, value in zip(periods, numeric_values, strict=True)}
        overlap = [(month, value) for month, value in zip(frame["TIME"], numeric_values, strict=True)
                   if month in prior.get(series, {})]
        details[series] = {
            "file": evidence["path"], "table_code": evidence["parameters"]["table"], "item_codes": items,
            "units": frame["UNIT_NAME"].drop_duplicates().tolist(), "rows": len(rows),
            "reported_rows": evidence["reported_rows"],
            "truncated": evidence["reported_rows"] != len(rows),
            "columns": frame.columns.tolist(), "dtype": {name: str(frame[name].dtype) for name in frame},
            "start_month": str(present[0]), "end_month": str(present[-1]), "missing_months": missing,
            "invalid_months": int(periods.isna().sum()), "invalid_values": decimal_errors,
            "duplicate_key_rows": duplicates, "complete_quarters": int(month_counts.eq(3).sum()),
            "partial_quarters": {str(key): int(value) for key, value in month_counts[month_counts.ne(3)].items()},
            "previous_task_overlapping_months": len(overlap),
            "months_changed_from_previous_task": [month for month, value in overlap
                                                  if value != Decimal(prior[series][month])],
        }
    if monthly_cpi:
        cpi = pd.Series(monthly_cpi).sort_index()
        quarters = cpi.index.asfreq("Q")
        avg_cpi = cpi.groupby(quarters).mean().where(cpi.groupby(quarters).size().eq(3)).dropna()
        avg_cpi.index = avg_cpi.index.year * 4 + avg_cpi.index.quarter - 1
    else:
        avg_cpi = pd.Series(dtype=float)
    return details, avg_cpi


def read_panel(scope):
    frames = []
    evidence = []
    for year in range(2021, 2026):
        pattern = "admin-dong" if scope == "dong" else "commercial-area"
        paths = []
        for prefix in ("estimated-sales", "stores"):
            name = f"{prefix}-seoul-{pattern}-{year}.zip"
            candidates = [RAW / name, RAW / "task-002" / name, RAW / "task-002-r1" / name]
            paths.append(next((path for path in candidates if path.is_file()), None))
        if any(path is None for path in paths):
            continue
        sales, _ = csv_archive(paths[0])
        stores, _ = csv_archive(paths[1])
        if scope == "dong":
            sales = sales.rename(columns=dict(DONG_KEYS, 당월_매출_금액="sales"))
            stores = stores.rename(columns=DONG_STORES)
        else:
            sales = sales.rename(columns=SALES).rename(columns={"area": "region"})
            stores = rename_stores(stores).rename(columns={"area": "region"})
        sales = sales[[*PANEL_KEY, "sales"]].copy()
        stores = stores[[*PANEL_KEY, *STORE_METRICS]].copy()
        for key_frame in (sales, stores):
            assert not key_frame[PANEL_KEY].isna().any(axis=None), (scope, year)
            assert not key_frame.duplicated(PANEL_KEY).any(), (scope, year)
            assert set(key_frame["quarter"]) == {f"{year}{q}" for q in range(1, 5)}, (scope, year)
        sales["sales"] = pd.to_numeric(sales["sales"], errors="raise").astype("Int64")
        for name in STORE_METRICS:
            stores[name] = pd.to_numeric(stores[name], errors="raise").astype("Int64")
        outer = stores.merge(sales, on=PANEL_KEY, how="outer", validate="one_to_one", indicator=True)
        left = outer.loc[outer["_merge"].ne("right_only")].copy()
        assert len(left) == len(stores), (scope, year)
        assert outer["sales"].sum() == sales["sales"].sum()
        assert all(left[name].sum() == stores[name].sum() for name in STORE_METRICS)
        left["sales_key_present"] = left["_merge"].eq("both")
        left["sales_observed"] = left["sales_key_present"] & left["sales"].notna()
        left["sales_zero"] = left["sales_observed"] & left["sales"].eq(0).fillna(False)
        left["sales_source_null"] = left["sales_key_present"] & left["sales"].isna()
        left["sales_key_absent"] = ~left["sales_key_present"]
        left["industry_observed_anywhere_in_year"] = left["industry"].isin(sales["industry"])
        left["scope"] = scope
        evidence.append({
            "scope": scope, "year": year, "store_rows": len(stores), "sales_rows": len(sales),
            "matched_keys": int(left["sales_key_present"].sum()), "sales_only_rows": len(outer)-len(left),
            "store_left_after": len(left), "outer_rows": len(outer),
            "sales_zero_rows_in_source": int(sales["sales"].eq(0).sum()),
            "sales_null_rows_in_source": int(sales["sales"].isna().sum()),
            "files": [p.relative_to(ROOT).as_posix() for p in paths],
        })
        frames.append(left.drop(columns="_merge"))
    if not frames:
        raise RuntimeError(f"No source year pairs for {scope}")
    panel = pd.concat(frames, ignore_index=True)
    panel["year"] = panel["quarter"].str[:4].astype(int)
    panel["quarter_index"] = panel["year"] * 4 + panel["quarter"].str[-1].astype(int) - 1
    return panel, evidence


def missingness(panel):
    year = panel.loc[panel["year"].eq(2025)].copy()
    year["store_size"] = pd.cut(year["all_stores"], [-1, 0, 1, 4, 9, 19, 49, float("inf")],
                                labels=["0", "1", "2-4", "5-9", "10-19", "20-49", "50+"])
    tables = []
    for name, field in (("industry", "industry"), ("region", "region"),
                        ("quarter", "quarter"), ("store_size", "store_size")):
        for support_name, part in (
            ("all_store_industries", year),
            ("industries_observed_in_sales_year", year.loc[year["industry_observed_anywhere_in_year"]]),
        ):
            table = summarize(part, ["scope", field]).rename(columns={field: "bucket"})
            table["dimension"] = name
            table["industry_support"] = support_name
            tables.append(table)
    return pd.concat(tables, ignore_index=True)


def summarize(panel, keys):
    grouped = panel.groupby(keys, observed=True, dropna=False).agg(
        store_rows=("region", "size"), observed_sales_rows=("sales_observed", "sum"),
        sales_source_null=("sales_source_null", "sum"), sales_key_absent=("sales_key_absent", "sum"),
        sales_observed_zero=("sales_zero", "sum"), stores_observed=("stores", "sum"),
        all_stores_observed=("all_stores", "sum"), openings=("opens", "sum"), closures=("closes", "sum"),
        distinct_regions=("region", "nunique"),
    ).reset_index()
    grouped["sales_unobserved_rate"] = (
        (grouped["sales_key_absent"]+grouped["sales_source_null"])/grouped["store_rows"]
    ).round(8)
    return grouped


def candidate_continuity(panel):
    core = panel.loc[panel["industry"].isin(CANDIDATES)].copy()
    both = core.loc[core["sales_observed"], ["scope", "industry", "region", "quarter_index"]].copy()
    both = both.sort_values(["scope", "industry", "region", "quarter_index"])
    key = ["scope", "industry", "region"]
    grouped = both.groupby(key)
    both["run_break"] = grouped["quarter_index"].diff().ne(1)
    both["run_id"] = both.groupby(key)["run_break"].cumsum()
    longest = both.groupby([*key, "run_id"]).size().groupby(level=key).max()
    coverage = summarize(core, ["scope", "industry", "quarter"])
    coverage["name"] = coverage["industry"].map(CANDIDATES)
    result = longest.to_frame("longest_run").reset_index()
    summary = result.groupby(["scope", "industry"])["longest_run"].agg(
        regions_with_joint_observation="size", longest_joint_run="max",
        regions_at_least_4_quarters=lambda values: int(values.ge(4).sum()),
        regions_at_least_8_quarters=lambda values: int(values.ge(8).sum()),
        regions_at_least_12_quarters=lambda values: int(values.ge(12).sum()),
    ).reset_index()
    return coverage, summary


def label_candidates(panel, cpi):
    core = panel.loc[panel["industry"].isin(CANDIDATES)].copy()
    values = ["quarter_index", "region", "industry", "sales", "all_stores", "open_rate", "close_rate"]
    lag = core[values].copy()
    lag["quarter_index"] += 4
    label = core[values].merge(lag, on=values[:3], how="left", suffixes=("", "_lag"),
                               validate="one_to_one", indicator="lag_join")
    label["has_year_ago"] = label["lag_join"].eq("both")
    label["nominal_pair"] = label["sales"].notna() & label["sales_lag"].gt(0).fillna(False)
    label["stores_pair"] = label["all_stores"].ge(0).fillna(False) & label["all_stores_lag"].gt(0).fillna(False)
    label["rates_present"] = (label["all_stores"].gt(0).fillna(False)
                              & label["open_rate"].notna() & label["close_rate"].notna())
    current_cpi = label["quarter_index"].map(cpi)
    previous_cpi = label["quarter_index"].sub(4).map(cpi)
    label["valid_target"] = (label["nominal_pair"] & label["stores_pair"] & label["rates_present"]
                             & current_cpi.gt(0) & previous_cpi.gt(0))
    sales_ratio = label["sales"].astype(float).div(label["sales_lag"].astype(float))
    real_ratio = sales_ratio.mul(previous_cpi).div(current_cpi)
    store_ratio = label["all_stores"].astype(float).div(label["all_stores_lag"].astype(float))
    votes = (real_ratio.le(0.90).astype(int) + store_ratio.le(0.95).astype(int)
             + label["close_rate"].gt(label["open_rate"]).fillna(False).astype(int))
    label["rule_2of3"] = votes.ge(2).astype("boolean").where(label["valid_target"])
    label["rule_3of3"] = votes.ge(3).astype("boolean").where(label["valid_target"])

    base = core[["quarter_index", "region", "industry", "sales_observed"]].copy()
    results = []
    for horizon in range(1, 5):
        future = label.copy()
        future["quarter_index"] -= horizon
        joined = base.merge(future, on=values[:3], how="left", validate="one_to_one", indicator="future_join")
        for industry, group in joined.groupby("industry"):
            future_present = group["future_join"].eq("both")
            year_ago = group["has_year_ago"].eq(True)
            valid = group["valid_target"].eq(True)
            fully_observed = valid & group["sales_observed"]
            from_2024 = (group["quarter_index"].ge(2024*4)
                         & group["quarter_index"].add(horizon-4).ge(2024*4))
            recent = fully_observed & from_2024
            assert int((~future_present).sum()+(future_present & ~year_ago).sum()
                       +(year_ago & ~valid).sum()+valid.sum()) == len(group)
            results.append({
                "scope": str(panel["scope"].iloc[0]), "industry": industry, "name": CANDIDATES[industry],
                "horizon": horizon, "base_store_rows": len(group),
                "no_target_store_row": int((~future_present).sum()),
                "target_without_yoy_store_row": int((future_present & ~year_ago).sum()),
                "yoy_present_but_label_unknown": int((year_ago & ~valid).sum()),
                "yoy_present_without_sales_pair": int((year_ago & ~group["nominal_pair"].eq(True)).sum()),
                "has_label_any_base": int(valid.sum()),
                "has_label_and_base_sale": int(fully_observed.sum()),
                "valid_label_without_base_sale": int((valid & ~group["sales_observed"]).sum()),
                "rule_2of3_positive": int(group.loc[fully_observed, "rule_2of3"].sum()),
                "rule_2of3_negative": int((~group.loc[fully_observed, "rule_2of3"]).sum()),
                "rule_3of3_positive": int(group.loc[fully_observed, "rule_3of3"].sum()),
                "rule_3of3_negative": int((~group.loc[fully_observed, "rule_3of3"]).sum()),
                "base_quarters_supported": int(group.loc[fully_observed, "quarter_index"].nunique()),
                "target_regions_supported": int(group.loc[fully_observed, "region"].nunique()),
                "post_2024_label_and_base_sale": int(recent.sum()),
                "post_2024_rule_2of3_positive": int(group.loc[recent, "rule_2of3"].sum()),
                "post_2024_rule_3of3_positive": int(group.loc[recent, "rule_3of3"].sum()),
            })
    return pd.DataFrame(results)


def analyze():
    OUT.mkdir(parents=True, exist_ok=True)
    ecos, cpi = ecos_profiles()
    evidence = []
    tables = {"missingness": [], "candidate-quarter": [], "candidate-continuity": [], "label-candidates": []}
    for scope in ("dong", "area"):
        panel, runs = read_panel(scope)
        evidence.extend(runs)
        quarter, continuity = candidate_continuity(panel)
        tables["missingness"].append(missingness(panel))
        tables["candidate-quarter"].append(quarter)
        tables["candidate-continuity"].append(continuity)
        tables["label-candidates"].append(label_candidates(panel, cpi))
    write_json("task-002-r1-analysis.json", {
        "years_read": evidence, "ecos": ecos,
        "complete_cpi_quarters": len(cpi), "forecasts_or_model_training": False,
    })
    for name, parts in tables.items():
        pd.concat(parts, ignore_index=True).to_csv(OUT / f"task-002-r1-{name}.csv", index=False)
    return evidence, ecos


if __name__ == "__main__":
    evidence, ecos = analyze()
    print("연도별 상권 파일 쌍", len(evidence), "| ECOS 계열", len(ecos))
