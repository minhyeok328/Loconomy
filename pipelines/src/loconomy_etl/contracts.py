import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime

SOURCES = {"R-APT", "C-SALES-DONG", "C-STORES-DONG", "C-SALES-AREA", "C-STORES-AREA"}
INDUSTRIES = {"CS100001": "한식음식점", "CS200028": "미용실", "CS100010": "커피-음료"}
VERIFIED_EVIDENCE = {"OFFICIAL_PUBLICATION", "VERIFIED_ARCHIVE", "COLLECTION_SNAPSHOT"}


@dataclass(frozen=True, order=True)
class Scope:
    source: str
    area: str
    start: date
    end_exclusive: date
    extraction: str = "official-file-v1"

    def __post_init__(self) -> None:
        if self.source not in SOURCES or not self.area or self.start >= self.end_exclusive:
            raise ValueError("invalid source scope")
        if self.start < date(2021, 1, 1):
            raise ValueError("outside M01 target period")
        if self.extraction != "official-file-v1":
            raise ValueError("unverified scope or filter definition")


@dataclass(frozen=True)
class Snapshot:
    scope: Scope
    sha256: str
    completeness: str
    collected_at: datetime
    availability_basis: str
    evidence_type: str
    evidence_ref: str
    available_at: datetime | None
    assumed_available_at: datetime | None = None
    revision_order: int | None = None

    def __post_init__(self) -> None:
        values = [self.collected_at, self.available_at, self.assumed_available_at]
        if any(v is not None and v.utcoffset() is None for v in values):
            raise ValueError("a timezone is required; do not infer one from a date")
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("invalid content hash")
        if self.completeness not in {"COMPLETE", "PARTIAL", "PENDING", "UNKNOWN"}:
            raise ValueError("invalid completeness")
        match self.availability_basis:
            case "VERIFIED":
                if self.evidence_type not in VERIFIED_EVIDENCE or not self.evidence_ref:
                    raise ValueError("verified version has no supported evidence")
                if self.available_at is None or self.assumed_available_at is not None:
                    raise ValueError("verified version requires the evidenced timestamp only")
                if self.evidence_type == "COLLECTION_SNAPSHOT" and self.available_at != self.collected_at:
                    raise ValueError("collection evidence cannot backdate the retrieved bytes")
            case "ASSUMED":
                if self.available_at is not None or self.assumed_available_at is None:
                    raise ValueError("a delay assumption is not a verified timestamp")
                if not self.evidence_ref:
                    raise ValueError("record the delay assumption")
            case "UNKNOWN":
                if self.available_at is not None or self.assumed_available_at is not None:
                    raise ValueError("unsupported timestamp must remain unknown")
            case _:
                raise ValueError("invalid availability")


def select_snapshots(
    versions: list[Snapshot], *, as_of: datetime, track: str
) -> tuple[list[Snapshot], list[dict]]:
    if track not in {"A", "B"} or as_of.utcoffset() is None:
        raise ValueError("track and timezone-aware as_of are required")
    groups: dict[Scope, list[tuple[Snapshot, datetime]]] = defaultdict(list)
    exclusions: list[dict] = []
    for v in versions:
        effective = v.available_at if v.availability_basis == "VERIFIED" else (
            v.assumed_available_at if track == "A" else None
        )
        reason = (
            "INCOMPLETE" if v.completeness != "COMPLETE"
            else "PIT_UNVERIFIED" if effective is None
            else "FUTURE_VERSION" if effective > as_of
            else None
        )
        if reason is None and effective is not None:
            groups[v.scope].append((v, effective))
        else:
            exclusions.append({"source": v.scope.source, "sha256": v.sha256, "reason": reason})
    selected = []
    for key, values in sorted(groups.items()):
        ordering = all(v.revision_order is not None and v.availability_basis == "VERIFIED" for v, _ in values)
        if any(v.revision_order is not None for v, _ in values) and not ordering and len(
            {v.sha256 for v, _ in values}
        ) > 1:
            viable = []
        else:
            def rank(item: tuple[Snapshot, datetime]) -> int | datetime:
                v, effective = item
                if ordering and v.revision_order is not None:
                    return v.revision_order
                return effective
            best = max(rank(x) for x in values)
            viable = [v for v, ts in values if rank((v, ts)) == best]
        if not viable or len({v.sha256 for v in viable}) != 1:
            exclusions.append({"source": key.source, "reason": "VERSION_ORDER_CONFLICT"})
            continue
        # The same bytes may be recovered multiple times; use a deterministic evidence record.
        winner = min(viable, key=lambda v: (v.collected_at, v.evidence_type, v.evidence_ref))
        selected.append(winner)
        exclusions.extend({"source": key.source, "sha256": v.sha256, "reason": "SUPERSEDED"}
                          for v, _ in values if v != winner)
    conflicting = {
        a.scope
        for a in selected
        for b in selected
        if a.scope != b.scope and a.scope.source == b.scope.source
        and (a.scope.area == b.scope.area or "SEOUL" in {a.scope.area, b.scope.area})
        and a.scope.start < b.scope.end_exclusive and b.scope.start < a.scope.end_exclusive
    }
    exclusions.extend({"source": s.source, "reason": "OVERLAPPING_SCOPE"} for s in sorted(conflicting))
    return [v for v in selected if v.scope not in conflicting], exclusions
