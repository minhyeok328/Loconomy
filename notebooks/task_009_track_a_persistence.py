# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.2.4", "pandas==2.2.3", "scikit-learn==1.8.0"]
# ///
"""Two-quarter commercial decline: aggregate-only historical ranking experiment."""

import argparse
import hashlib
import json
import math
import platform
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def main():
    P = argparse.ArgumentParser(description=__doc__)
    P.add_argument("--repo", type=Path, required=True)
    P.add_argument("--out", type=Path, required=True)
    a = P.parse_args()

    def hash_file(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    raw = a.repo / "data/raw"
    manifest = json.loads(
        (a.repo / "data/manifests/task-008-seoul-commercial-index.json").read_text(
            encoding="utf-8-sig"
        )
    )["inputs"]
    if a.out.resolve().is_relative_to(a.repo.resolve()) or a.out.exists():
        raise ValueError("Choose a new output file outside the repository")
    ids = {"CS100001": "한식", "CS200028": "미용실", "CS100010": "커피·음료"}
    q, t, area, ind = ("기준_년분기_코드", "상권_구분_코드", "상권_코드", "서비스_업종_코드")
    val, stock, op, cl = ("당월_매출_금액", "유사_업종_점포_수", "개업_점포_수", "폐업_점포_수")
    keys = [q, t, area, ind]

    # Verify only the six specified input archives; missing sales are never zero-filled.
    d = {}
    selected = {}
    for src, pfx, cols in [
        ("C-SALES-AREA", "estimated-sales", [val]),
        ("C-STORES-AREA", "stores", [stock, op, cl]),
    ]:
        frames = []
        for yr in (2021, 2022, 2023):
            (ref,) = [x for x in manifest if x["source"] == src and x["start"].startswith(str(yr))]
            path = (
                raw
                / ("task-002" if yr == 2021 else "task-002-r1")
                / f"{pfx}-seoul-commercial-area-{yr}.zip"
            )
            for candidate in (
                path,
                raw / ref["path"],
                path.with_name(Path(ref["path"]).name),
                raw / path.name,
            ):
                if candidate.is_file() and hash_file(candidate) == ref["sha256"]:
                    path = candidate
                    break
            else:
                raise ValueError(f"Missing or unverified {src} archive for {yr}")
            x = pd.read_csv(
                path,
                usecols=keys + cols,
                encoding=ref["encoding"],
                dtype={k: "string" for k in (area, t, ind)},
            )
            assert (
                (x[q] // 10 == yr).all()
                and len(x) == ref["expected_rows"]
                and x[keys].notna().all().all()
                and (not x.duplicated(keys).any())
            )
            x = x[x[ind].isin(ids)].copy()
            for k in cols:
                x[k] = pd.to_numeric(x[k], errors="raise").astype("Int64")
                assert x[k].dropna().ge(0).all()
            selected[f"{pfx}-seoul-commercial-area-{yr}.zip"] = dict(
                rows=ref["expected_rows"], sha256=hash_file(path)
            )
            frames.append(x)
        d[src] = pd.concat(frames)
    u = d["C-SALES-AREA"].merge(d["C-STORES-AREA"], on=keys, how="outer", validate="one_to_one")
    assert not u.duplicated([q, area, ind]).any()
    prev = u[keys + [val, stock]].copy()
    prev[q] += 10
    prev = prev.rename(columns={k: k + "_prior" for k in (val, stock)})
    b = u[u[q].between(20221, 20234)].merge(prev, on=keys, how="left", validate="one_to_one")

    # Establish the three-signal candidate and cross-check every nullable label.
    def yoy(n, o, thr):
        return (100 * n <= (100 - thr) * o).where(o.gt(0))

    s1 = yoy(b[val], b[val + "_prior"], 10)
    s2 = yoy(b[stock], b[stock + "_prior"], 5)
    s3 = b[cl].gt(b[op])
    flags = pd.DataFrame({"s": s1, "n": s2, "c": s3})
    b["y"] = flags.sum(axis=1, min_count=3).ge(2).where(flags.notna().all(axis=1)).astype("boolean")
    warnings.simplefilter("error", ConvergenceWarning)
    assert len(b) == 36522 and b.y.notna().sum() == 28279 and (b.y.sum() == 3925)

    def ix(quarter):
        return (quarter // 10 - 2021) * 4 + quarter % 10 - 1

    def name(n):
        return f"{2021 + n // 4}Q{n % 4 + 1}"

    def group(y0, y1):
        """Class: first quarter clear (0), first only (1), or both positive (2)."""
        if pd.isna(y0) or pd.isna(y1):
            return np.nan
        return int(y0) * (1 + int(y1))

    assert [group(0, 0), group(0, 1), group(1, 0), group(1, 1)] == [0, 0, 1, 2] and math.isnan(
        group(0, None)
    )

    def matured(ends, issue):
        return ends <= issue - 2

    assert matured(ix(20224), ix(20232)) and (not matured(ix(20231), ix(20232)))

    def scalar_label(s, sp, n, np_, o, c):
        if None in [s, sp, n, np_, o, c] or sp == 0 or np_ == 0:
            return None
        return sum((100 * s <= 90 * sp, 100 * n <= 95 * np_, c > o)) >= 2

    assert (
        scalar_label(90, 100, 95, 100, 1, 1)
        and (not scalar_label(91, 100, 95, 100, 1, 1))
        and (scalar_label(1, 0, 1, 1, 1, 1) is None)
    )
    for s, sp, n, n0, o, c, y in b[
        [val, val + "_prior", stock, stock + "_prior", op, cl, "y"]
    ].itertuples(index=False, name=None):
        expected = scalar_label(*[None if pd.isna(i) else int(i) for i in [s, sp, n, n0, o, c]])
        assert expected is None and pd.isna(y) or (expected is not None and bool(y) == expected)

    # Map labels to their own quarter, then anchor every feature frame two quarters earlier.
    b["obs"] = b[q].map(ix)
    ent = [t, area, ind]
    labs = {
        (int(o), *k): int(y)
        for o, *k, y in b[["obs", *ent, "y"]].dropna().itertuples(index=False, name=None)
    }
    f = b[b.y.notna()].copy()
    f["close_pressure"] = np.arcsinh(
        (f[cl] - f[op]).astype(float) / np.maximum(1.0, f[stock].astype(float))
    )
    f["sales_growth"] = np.log1p(f[val].astype(float)) - np.log1p(f[val + "_prior"].astype(float))
    f["store_growth"] = np.log1p(f[stock].astype(float)) - np.log1p(
        f[stock + "_prior"].astype(float)
    )
    f["store_level"] = np.log1p(f[stock].astype(float))
    f["sales_level"] = np.log1p(f[val].astype(float))
    f["burden"] = flags.loc[f.index].sum(axis=1).astype(int)
    f["target"] = f.obs + 2
    f["end"] = f.target + 1
    f["tie"] = [
        hashlib.sha256("|".join(k).encode()).hexdigest()
        for k in f[ent].itertuples(index=False, name=None)
    ]
    f["class"] = [
        group(labs.get((u, *key)), labs.get((u + 1, *key)))
        for u, *key in f[["target", *ent]].itertuples(index=False, name=None)
    ]
    f = f[f.target <= ix(20233)].reset_index(drop=True)
    assert not f.duplicated(["target", "tie"]).any()
    heads = {"single": lambda z: z == 1, "persistent": lambda z: z == 2, "first": lambda z: z > 0}
    num = ["sales_growth", "store_growth", "close_pressure", "sales_level", "store_level", "burden"]
    cat = [t, ind]

    def prep():
        return Pipeline(
            [
                (
                    "x",
                    ColumnTransformer(
                        [
                            ("num", StandardScaler(), num),
                            ("cat", OneHotEncoder(handle_unknown="ignore"), cat),
                        ]
                    ),
                ),
                (
                    "clf",
                    LogisticRegression(
                        C=1.0, solver="lbfgs", max_iter=1000, tol=1e-07, random_state=518
                    ),
                ),
            ]
        )

    def metrics(g, sc, h):
        """Top-k is selected before restricting to cases with verifiable future outcomes."""
        z = g[g["class"].notna()]
        y = heads[h](z["class"])
        cap = g["alert_" + sc]
        known = cap & g["class"].notna()
        good = int((known & heads[h](g["class"])).sum())
        k = int(known.sum())
        budget = int(cap.sum())
        return dict(
            n=len(z),
            positives=int(y.sum()),
            base=float(y.mean()),
            average_precision=float(average_precision_score(y, z[sc])),
            alert_budget=budget,
            alert_observed=k,
            hits=good,
            precision=good / k if k else None,
            recall=good / max(1, int(y.sum())),
            precision_bounds=[good / budget, (good + budget - k) / budget] if budget else None,
        )

    def mark(g, col):
        order = g.sort_values([col, "tie"], ascending=[False, True], kind="mergesort").index
        k = math.ceil(len(g) / 10)
        v = pd.Series(False, index=g.index)
        v.loc[order[:k]] = True
        return v

    def pack(g):
        r = {
            "scored": len(g),
            "evaluable": int(g["class"].notna().sum()),
            "first_only_evaluable": int(g["firstknown"].notna().sum()),
            "classes": {str(int(k)): int(v) for k, v in g["class"].dropna().value_counts().items()},
            "heads": {},
        }
        for h in heads:
            r["heads"][h] = {
                sc: metrics(g, sc + "_" + h, h) for sc in ["model", "history", "direct", "constant"]
            }
        return r

    out = {
        "method": "t=start of target quarter; inputs available through t-2; matured train end <=t-2, both outcomes t,t+1 known; 2021-23 source snapshots only",
        "features": num + cat,
        "sha256_inputs": selected,
        "crosschecked_labels": [36522, 28279, 3925],
        "versions": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "sklearn": sklearn.__version__,
        },
        "quarters": {},
    }
    agg = []

    # Train on fully matured outcome pairs; score all currently eligible entities.
    for issue in (ix(20232), ix(20233)):
        train = f[matured(f.end, issue) & f["class"].notna()].copy()
        g = f[f.target == issue].copy()
        assert (
            len(train)
            and train.end.max() <= g.obs.min()
            and (g.obs.max() == issue - 2)
            and (len(set(train["class"])) == 3)
        )
        g["firstknown"] = [
            labs.get((u, *ent))
            for u, *ent in g[["target", *ent]].itertuples(index=False, name=None)
        ]
        model = prep().fit(train, train["class"].astype(int))
        p = model.predict_proba(g)
        assert list(model[-1].classes_) == [0, 1, 2] and np.allclose(p.sum(1), 1)
        g["model_single"], g["model_persistent"], g["model_first"] = (
            p[:, 1],
            p[:, 2],
            p[:, 1] + p[:, 2],
        )
        for h, hf in heads.items():
            yy = hf(train["class"])
            prior = float(yy.mean())
            aggct = (
                pd.DataFrame({"burden": train.burden, "yy": yy})
                .groupby("burden")
                .yy.agg(["sum", "count"])
            )
            rates = ((aggct["sum"] + 2 * prior) / (aggct["count"] + 2)).to_dict()
            g["history_" + h] = g.burden.map(rates).fillna(prior)
            g["direct_" + h] = g.burden + 0.5 * (0.5 - np.arctan(g.sales_growth) / np.pi)
            g["constant_" + h] = prior
            for sc in ["model", "history", "direct", "constant"]:
                c = sc + "_" + h
                g["alert_" + c] = mark(g, c)
        report = pack(g)
        report.update(
            train_n=len(train),
            train_targets=[name(n) for n in sorted(train.target.unique())],
            feature_cutoff=name(issue - 2),
            target_end=name(issue + 1),
        )
        out["quarters"][name(issue)] = report
        agg.append(g)

    # Summaries only: do not export entity keys, scores, or raw input rows.
    full = pd.concat(agg, ignore_index=True)
    out["pooled"] = pack(full)
    out["unseen_previous_signal_strata"] = {}
    for bb, w in full.groupby(full.burden >= 2):
        out["unseen_previous_signal_strata"]["recent_decline" if bb else "recent_non_decline"] = {
            "n": len(w),
            "known": int(w["class"].notna().sum()),
            "persistent": int(w["class"].eq(2).sum()),
            "model_persistent_known_alerts": int(
                (w.alert_model_persistent & w["class"].notna()).sum()
            ),
            "model_persistent_hits": int((w.alert_model_persistent & w["class"].eq(2)).sum()),
        }
    out["holdout_read"] = False
    a.out.write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: {
                    "n": v["scored"],
                    "known": v["evaluable"],
                    "stats": {
                        h: {
                            m: [
                                a["positives"],
                                round(a["average_precision"], 3),
                                a["hits"],
                                a["alert_observed"],
                                a["alert_budget"],
                            ]
                            for m, a in u.items()
                        }
                        for h, u in v["heads"].items()
                    },
                }
                for k, v in {**out["quarters"], "pool": out["pooled"]}.items()
            }
        )
    )
    print(out["unseen_previous_signal_strata"])


if __name__ == "__main__":
    main()
