import json
from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from .contracts import Snapshot, select_snapshots
from .eda import counts_by_quarter, counts_of_eligibility
from .mapping import SpatialIndex
from .source_index import entries, hash_file, quarter_bounds, read_rows
from .transform import commercial_mart, residential_mart

TRANSFORM_VERSION = "m01-etl-v1"


def dump(data) -> str:
    return json.dumps(data, default=str, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def write_atomic(filename: Path, lines) -> None:
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                            dir=filename.parent, delete=False) as file:
        path = Path(file.name)
        try:
            for line in lines:
                file.write(dump(line) + "\n")
        except Exception:
            path.unlink(missing_ok=True)
            raise
    path.replace(filename)


def audit(version: Snapshot) -> dict:
    return {
        "source": version.scope.source, "scope": {
            "area": version.scope.area, "start": str(version.scope.start),
            "end_exclusive": str(version.scope.end_exclusive),
            "definition": version.scope.extraction,
        }, "sha256": version.sha256, "completeness": version.completeness,
        "collected_at": version.collected_at.isoformat(),
        "available_at": version.available_at.isoformat() if version.available_at else None,
        "assumed_available_at": version.assumed_available_at.isoformat()
        if version.assumed_available_at else None,
        "availability_basis": version.availability_basis,
        "evidence_type": version.evidence_type, "evidence_ref": version.evidence_ref,
        "revision_order": version.revision_order,
    }


def build(index: Path, raw: Path, destination: Path, *, as_of: datetime, track: str,
          mapping: Path | None = None) -> dict:
    raw_dir, out = raw.resolve(), destination.resolve()
    if out.is_relative_to(raw_dir) or raw_dir.is_relative_to(out):
        raise ValueError("outputs and raw inputs need independent directory roots")
    versions, locators = entries(index, raw)
    selected, exclusions = select_snapshots(versions, as_of=as_of, track=track)
    if not selected:
        raise ValueError("no complete and eligible source snapshots at the requested cutoff")
    index_hash, mapping_hash = hash_file(index), hash_file(mapping) if mapping else None
    spatial = SpatialIndex(mapping)
    observations, transactions, verified_commercial = [], [], []
    stats, by_scope = Counter(), []
    txn_mappings = {}
    for source in selected:
        path, encoding, expected = locators[source]
        report = Counter()
        for row in read_rows(source, path, encoding):
            report["input_rows"] += 1
            if row is None:
                report["outside_m01_industries"] += 1
                continue
            report["m01_rows"] += 1
            row["source_sha256"] = source.sha256
            row["source_record_key"] = f"{source.sha256}:{row['source_record_key']}"
            if "contract_date" in row:
                low = date.fromisoformat(row["contract_date"])
                high = low + timedelta(days=1)
            else:
                low, high = quarter_bounds(row["quarter"])
            code, status = spatial.assign(row, low, high, as_of)
            report[f"mapping_{status.lower()}"] += 1
            row["spatial_status"] = status
            row["verified_space_code"] = code
            if "spatial_grain" in row:
                observations.append(row)
                # Native-code EDA is permitted even if historical space was not verified.
                if code is not None:
                    verified_commercial.append(row)
            else:
                transactions.append(row)
                if code is not None:
                    txn_mappings[row["source_record_key"]] = code
        if report["input_rows"] != expected:
            raise ValueError(f"{source.scope.source} source completeness count diverged")
        stats.update(report)
        by_scope.append({"source": source.scope.source, "start": str(source.scope.start), **report})

    # Separate source-code observations from any site or historically valid geography.
    exploratory = commercial_mart([{k: v for k, v in row.items() if k != "verified_space_code"}
                                  for row in observations])
    residential, transaction_report = residential_mart(transactions, mappings=txn_mappings)
    commercial = commercial_mart(verified_commercial)
    source_observations = [{"source": "R-APT", **r} for r in transactions] + observations
    dedupe = {
        ("source", x["source"], x["source_record_key"]) for x in source_observations
    }
    if len(dedupe) != len(source_observations):
        raise ValueError("duplicate selected observations")
    code_hash = sha256(dump({p.name: hash_file(p) for p in sorted(Path(__file__).parent.glob("*.py"))}).encode()).hexdigest()
    desc = {"transform": TRANSFORM_VERSION, "transform_sha256": code_hash, "track": track, "as_of": as_of.isoformat(),
            "catalog_sha256": index_hash, "mapping_sha256": mapping_hash,
            "mapping_version": spatial.version, "sources": [audit(s) for s in selected]}
    version = sha256(dump(desc).encode()).hexdigest()
    summary = {
        "input": dict(stats), "by_source_scope": by_scope,
        "transactions": transaction_report if any(s.scope.source == "R-APT" for s in selected) else None,
        "observational_commercial": counts_by_quarter(exploratory),
        "observational_diagnostics": counts_of_eligibility(exploratory),
        "historically_mapped_residential_rows": len(residential),
        "historically_mapped_commercial_rows": len(commercial),
        "eligibility": {
            "track": track, "track_b_inputs_with_verified_mapping": track == "B" and bool(commercial or residential),
            "model_training_or_serving_approved": False,
            "partial_observation_label_default_allowed": False,
            "limitations": ["No automatic spatial allocation or current-code backfill",
                            "No model, publication, or unproved threshold",
                            "Source-native exploratory metrics are not PIT model inputs"],
        },
    }
    result = destination / version
    result.mkdir(parents=True, exist_ok=True)
    outputs = {"source-observations.jsonl": source_observations,
               "residential-quarterly.jsonl": residential,
               "commercial-quarterly.jsonl": commercial,
               "exploratory-commercial.jsonl": exploratory,
               "eda.json": [summary]}
    for f, content in outputs.items():
        write_atomic(result / f, content)
    manifest = {**desc, "dataset_version": version, "excluded": exclusions,
                "quality_status": "VALIDATED_SELECTED_INPUTS_ONLY",
                "outputs": {f: {"rows": len(rows), "sha256": hash_file(result / f)}
                            for f, rows in outputs.items()}}
    # Commit marker written after all content; no publication or active-serving flags.
    write_atomic(result / "manifest.json", [manifest])
    return {"version": version, "manifest": str(result / "manifest.json"), "eda": summary}
