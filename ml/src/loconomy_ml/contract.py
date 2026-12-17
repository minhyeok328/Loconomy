"""Internal M01 experiment constraints. Not an approval or serving interface."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from math import isfinite
from typing import Literal

Track = Literal["A", "B"]
Model = Literal["ML-01", "ML-02", "ML-03"]
MARKETS = {
    "ML-01": ("APARTMENT",),
    "ML-02": ("APARTMENT",),
    "ML-03": ("CS100001", "CS200028", "CS100010"),
}


def quarter_start(index: int) -> datetime:
    year, offset = divmod(index, 4)
    return datetime(year, 1 + offset * 3, 1, tzinfo=timezone(timedelta(hours=9))).astimezone(UTC)


def timestamp(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


@dataclass(frozen=True)
class Feature:
    value: float | None
    observed_end: datetime
    source_version: str
    available_at: datetime | None
    assumed_available_at: datetime | None = None
    availability_evidence: str = ""
    space_verified: bool = False
    space_version: str = ""
    space_available_at: datetime | None = None

    def eligible(self, anchor: int, as_of: datetime, track: Track) -> bool:
        if (
            self.value is None
            or not isfinite(self.value)
            or not self.source_version
            or not timestamp(as_of)
            or not timestamp(self.observed_end)
            or self.observed_end > min(as_of, quarter_start(anchor + 1))
        ):
            return False
        if track == "B":
            return (
                bool(self.availability_evidence and self.space_version)
                and self.space_verified
                and self.available_at is not None
                and timestamp(self.available_at)
                and self.observed_end <= self.available_at <= as_of
                and self.space_available_at is not None
                and timestamp(self.space_available_at)
                and self.space_available_at <= as_of
            )
        if track != "A":
            raise ValueError("unknown track")
        usable = self.available_at
        if usable is None or not self.availability_evidence:
            usable = self.assumed_available_at
        return bool(
            usable is not None and timestamp(usable) and self.observed_end <= usable <= as_of
        )


@dataclass(frozen=True)
class Decline:
    default: int | None
    sensitivity: int | None
    observed: int


def decline(signals: tuple[bool | None, bool | None, bool | None]) -> Decline:
    """Decision rule for already evaluated signals; not an approval of any threshold."""
    if len(signals) != 3 or any(type(x) is not bool and x is not None for x in signals):
        raise ValueError("expected exactly three boolean or unknown signals")
    observed = sum(value is not None for value in signals)
    candidate = 1 if signals.count(True) >= 2 else 0 if signals.count(False) >= 2 else None
    return Decline(candidate if observed == 3 else None, candidate, observed)


def forecast_change(reference: float, future: float) -> float | None:
    """Direct, cumulative change to a specific quarter. Never add horizon results."""
    if not isfinite(reference) or not isfinite(future) or reference <= 0 or future <= 0:
        return None
    return future / reference - 1.0


@dataclass(frozen=True)
class Row:
    key: str
    track: Track
    model: Model
    scope: str
    region: str
    anchor: int
    horizon: int
    as_of: datetime
    target_quarter: int
    label_end: datetime
    label_available: datetime
    label_version: str
    label_evidence: str
    target: float | None
    features: dict[str, Feature]
    signals: tuple[bool | None, bool | None, bool | None] | None = None
    synthetic: bool = False


@dataclass(frozen=True)
class Fold:
    anchor: int
    cutoff: datetime
    train: tuple[Row, ...]
    test: tuple[Row, ...]


def walk_forward(
    rows: list[Row],
    track: Track,
    model: Model,
    horizon: int,
    *,
    holdout_start: int,
) -> list[Fold]:
    """Purge overlapping labels; both observations and targets stay outside holdout."""
    if track not in ("A", "B") or model not in MARKETS:
        raise ValueError("unknown track or model")
    if horizon not in ((0,) if model == "ML-01" else (1, 2, 3, 4)):
        raise ValueError("horizon outside model contract")
    if any((row.track, row.model, row.horizon) != (track, model, horizon) for row in rows):
        raise ValueError("mixed track, model or horizon")
    keys = {row.key for row in rows}
    if len(keys) != len(rows) or "" in keys:
        raise ValueError("missing or duplicate observation key")
    if len({row.scope for row in rows}) > 1 or any(r.scope not in MARKETS[model] for r in rows):
        raise ValueError("mixed or unsupported approval scope")
    # The explicit target check ensures a horizon cannot be relabelled to bypass the boundary.
    if any(r.target_quarter != r.anchor + horizon for r in rows):
        raise ValueError("target quarter does not match model horizon")
    candidates = sorted(
        (row for row in rows if row.anchor < holdout_start and row.target_quarter < holdout_start),
        key=lambda row: (row.anchor, row.key),
    )
    if any(
        not all(timestamp(v) for v in (r.as_of, r.label_end, r.label_available)) for r in candidates
    ):
        raise ValueError("explicit timestamp offsets required")
    for r in candidates:
        if r.as_of < quarter_start(r.anchor):
            raise ValueError("as-of precedes the anchor")
        if model != "ML-01" and r.as_of >= quarter_start(r.target_quarter):
            raise ValueError("forecast requires a future target at the as-of")
        if r.label_end < r.as_of or r.label_available < r.label_end:
            raise ValueError("label cannot be used before observation ends")
        if model != "ML-01" and r.label_end < quarter_start(r.target_quarter + 1):
            raise ValueError("target quarter must be complete")
    candidates = [r for r in candidates if r.label_available < quarter_start(holdout_start)]
    folds = []
    for q in sorted({r.anchor for r in candidates}):
        test = tuple(r for r in candidates if r.anchor == q)
        cutoff = min(r.as_of for r in test)
        train = tuple(
            r
            for r in candidates
            if r.target_quarter < q
            and r.anchor < q
            and r.label_end < quarter_start(q)
            and r.label_available <= cutoff
        )
        if train:
            folds.append(Fold(q, cutoff, train, test))
    return folds
