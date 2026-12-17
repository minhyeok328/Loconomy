import json
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path


class SpatialIndex:
    """Use only evidence-backed mappings covering the requested observation period."""

    def __init__(self, path: Path | None):
        self.codes: dict[tuple[str, str], list[dict]] = defaultdict(list)
        self.parcels: dict[tuple[str, str], list[dict]] = defaultdict(list)
        self.version = None
        if path is None:
            return
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.version = doc["mapping_version"]
        for entry in doc["entries"]:
            if entry["kind"] == "APT_PARCEL":
                key = self.normal_parcel(entry["address"], entry["parcel"])
                self.parcels[key].append(entry)
            else:
                self.codes[entry["kind"], entry["source_code"]].append(entry)

    @staticmethod
    def normal_parcel(address: str, parcel: str) -> tuple[str, str]:
        return " ".join(address.split()), "".join(parcel.split())

    @staticmethod
    def candidates(values: Iterable[dict], start: date, end: date, as_of: datetime) -> set[str]:
        result = set()
        for v in values:
            if v.get("status") != "VERIFIED" or not v.get("evidence_ref") or not v.get("boundary_version"):
                continue
            lower = date.fromisoformat(v["valid_from"])
            upper = date.fromisoformat(v["valid_to"])  # unsourced open intervals are not assumed
            available = datetime.fromisoformat(v["available_at"])
            if available.utcoffset() is not None and available <= as_of and lower <= start < end <= upper:
                result.add(v["verified_code"])
        return result

    def assign(self, row: dict, start: date, end: date, as_of: datetime) -> tuple[str | None, str]:
        if "contract_date" in row:
            values = self.parcels[self.normal_parcel(row["raw_address"], row["raw_parcel"])]
        else:
            values = self.codes[row["spatial_grain"], row["raw_space_code"]]
        c = self.candidates(values, start, end, as_of)
        if len(c) == 1:
            return next(iter(c)), "VERIFIED"
        return None, "AMBIGUOUS" if c else "UNVERIFIED"
