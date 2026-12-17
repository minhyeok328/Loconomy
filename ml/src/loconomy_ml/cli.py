"""Synthetic smoke CLI. No private data reader, registry, final Holdout, or publisher."""

import argparse
import json
import os
from pathlib import Path

from .contract import MARKETS, Model, Track
from .evaluation import evaluate
from .fixture import synthetic


def track_locally(root: Path, report: dict) -> None:
    # The existing tracking dependency group intentionally stays outside the API runtime.
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    try:
        from mlflow import MlflowClient  # pyright: ignore[reportMissingImports]
    except ImportError as exc:
        raise RuntimeError("install the existing tracking group for local MLflow") from exc
    # No external URI/configuration is accepted. Tag every run as non-release.
    name = f"loconomy-fixture-track-{report['track']}"
    tracking_db = root / "tracking.db"
    artifact_dir = root / "mlflow-artifacts"
    if tracking_db.is_symlink() or artifact_dir.is_symlink():
        raise ValueError("tracker paths must stay within the local output directory")
    location = artifact_dir.as_uri()
    client = MlflowClient(tracking_uri=f"sqlite:///{tracking_db}")
    exp = client.get_experiment_by_name(name)
    if exp and exp.artifact_location != location:
        raise ValueError("existing experiment is not bound to this local artifact directory")
    eid = exp.experiment_id if exp else client.create_experiment(name, artifact_location=location)
    run = client.create_run(
        eid,
        tags={
            "loconomy.mode": "SYNTHETIC_ONLY",
            "loconomy.track": report["track"],
            "loconomy.approval": "NOT_ASSESSED",
            "loconomy.holdout": "NEVER_OPENED",
        },
    )
    rid = run.info.run_id
    try:
        for k in ("track", "model", "horizon", "scope", "holdout_start"):
            client.log_param(rid, k, str(report[k]))
        for fold in report["folds"]:
            for arm, metrics in fold.get("scores", {}).items():
                for metric, value in metrics.items():
                    if type(value) in (float, int):
                        client.log_metric(rid, f"{arm}.{metric}", float(value), step=fold["anchor"])
        client.log_dict(rid, report, "synthetic-evaluation.json")
        client.set_terminated(rid)
    except Exception:
        client.set_terminated(rid, status="FAILED")
        raise


def run(
    root: Path, track: Track, model: Model, horizon: int, scope: str, *, mlflow: bool = False
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    if horizon not in ((0,) if model == "ML-01" else (1, 2, 3, 4)):
        raise ValueError("invalid horizon for model")
    if scope not in MARKETS[model]:
        raise ValueError("unsupported scope for model")
    rows = synthetic(track, model, horizon, scope)
    report = evaluate(rows, track, model, horizon, holdout_start=max(r.anchor for r in rows) - 1)
    target = root / f"synthetic-{track}-{model}-{scope}-h{horizon}.json"
    # No model artifact or row-level result is written.
    with target.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    if mlflow:
        track_locally(root, report)
    print(f"SYNTHETIC ONLY: {track} {model} {scope} horizon={horizon} -> {target.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true", required=True)
    parser.add_argument("--track", choices=["A", "B"], required=True)
    parser.add_argument("--model", choices=list(MARKETS), required=True)
    parser.add_argument("--horizon", type=int, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mlflow", action="store_true", help="write local SQLite tracker only")
    args = parser.parse_args()
    run(args.out.resolve(), args.track, args.model, args.horizon, args.scope, mlflow=args.mlflow)


if __name__ == "__main__":
    main()
