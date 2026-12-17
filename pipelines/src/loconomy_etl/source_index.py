import json
from collections.abc import Iterator
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from .contracts import Scope, Snapshot
from .normalize import commercial, source_csv, transaction


def hash_file(path: Path) -> str:
    result = sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def entries(file: Path, raw: Path) -> tuple[list[Snapshot], dict[Snapshot, tuple[Path, str, int]]]:
    doc = json.loads(file.read_text(encoding="utf-8"))
    aliases = {}
    records: list[Snapshot] = []
    for spec in doc["inputs"]:
        relative = Path(spec["path"])
        path = (raw / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(raw.resolve()):
            raise ValueError("source path must remain within the explicit raw input root")
        digest = hash_file(path)
        if digest != spec["sha256"]:
            raise ValueError("source hash differs from the manifest")
        s = Scope(spec["source"], spec["area"], date.fromisoformat(spec["start"]),
                  date.fromisoformat(spec["end_exclusive"]))
        version = Snapshot(
            s, digest, spec["completeness"], datetime.fromisoformat(spec["collected_at"]),
            spec["availability_basis"], spec["evidence_type"], spec.get("evidence_ref", ""),
            datetime.fromisoformat(spec["available_at"]) if spec.get("available_at") else None,
            datetime.fromisoformat(spec["assumed_available_at"]) if spec.get("assumed_available_at")
            else None, spec.get("revision_order"),
        )
        count = spec["expected_rows"]
        if type(count) is not int or count <= 0:
            raise ValueError("expected provider row count must be a positive integer")
        aliases[version] = (path, spec["encoding"], count)
        records.append(version)
    return records, aliases


def quarter_bounds(code: str) -> tuple[date, date]:
    year, q = int(code[:4]), int(code[-1])
    return date(year, (q - 1) * 3 + 1, 1), date(year + (q == 4), q * 3 % 12 + 1, 1)


def read_rows(version: Snapshot, path: Path, encoding: str) -> Iterator[dict[str, Any] | None]:
    name = version.scope.source
    seen = set()
    with source_csv(path, name, encoding) as (header, reader):
        for rownum, raw in enumerate(reader, start=header + 1):
            if None in raw:
                raise ValueError("source row has extra columns")
            try:
                row = transaction(raw, rownum) if name == "R-APT" else commercial(raw, name, rownum)
                if row is None:
                    yield None
                    continue
                if name == "R-APT":
                    day = date.fromisoformat(row["contract_date"])
                    if not version.scope.start <= day < version.scope.end_exclusive:
                        raise ValueError("transaction lies outside input scope")
                    if not row["raw_address"].startswith("서울"):
                        raise ValueError("transaction lies outside Seoul")
                else:
                    left, right = quarter_bounds(row["quarter"])
                    if not version.scope.start <= left < right <= version.scope.end_exclusive:
                        raise ValueError("observation period lies outside input scope")
                    key = (row["quarter"], row["raw_space_code"], row["industry_code"],
                           row["extra_dimension_key"])
                    if key in seen:
                        raise ValueError("duplicate source grain")
                    seen.add(key)
            except ValueError as e:
                raise ValueError(f"{name} row {rownum}: {e}") from e
            yield row
