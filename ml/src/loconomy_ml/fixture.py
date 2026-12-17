"""Generated observations for plumbing only; outputs cannot be used as performance claims."""

from datetime import timedelta

from .contract import MARKETS, Feature, Model, Row, Track, decline, forecast_change, quarter_start


def synthetic(track: Track, model: Model, horizon: int, scope: str | None = None) -> list[Row]:
    scope = scope or MARKETS[model][0]
    start = 2020 * 4
    output = []
    for step in range(22):
        q = start + step
        target_q = q + horizon
        # Forecast begins late in the anchor quarter but remains before the target quarter.
        # This fixture uses lagged features, not unobserved current-quarter results.
        as_of = quarter_start(q) + timedelta(days=45)
        observed = quarter_start(q) - timedelta(days=20)
        release = observed + timedelta(days=14)
        label_end = quarter_start(target_q + 1) if model != "ML-01" else as_of + timedelta(days=1)
        label_release = label_end + timedelta(days=14)
        for index in range(8):
            region = f"fixture-district-{index % 4}"
            native = float(30 + step * 2 + index * 3)
            cross = float((step * 3 + index * 11) % 19)
            signal = (step + index) % 5 < 2
            signals = (
                signal if index != 7 else None,
                (step + index) % 3 < 1,
                (step + 2 * index) % 5 < 3,
            )
            target = None
            if model == "ML-01":
                target = 240_000_000 + native * 2_000_000 + cross * 1_300_000
            elif model == "ML-02":
                target = forecast_change(100 + native, 100 + native + cross - 5 + horizon)
            else:
                answer = decline(signals).default
                target = None if answer is None else float(answer)
            features = {
                name: Feature(
                    value=value,
                    observed_end=observed,
                    source_version=f"fixture-{step}-{name}",
                    available_at=release if track == "B" else None,
                    assumed_available_at=release if track == "A" else None,
                    availability_evidence="fixture-only" if track == "B" else "",
                    space_verified=track == "B",
                    space_version="fixture-boundary",
                    space_available_at=observed,
                )
                for name, value in {
                    "control": float(step % 4),
                    "native": native,
                    "cross": cross if index != 6 else None,
                    "similar_price": 235_000_000 + native * 2_000_000,
                    "seasonal_change": ((index + step) % 5 - 2) / 100,
                    "prior_decline": float((index + step) % 2),
                }.items()
            }
            output.append(
                Row(
                    f"{track}/{model}/{scope}/{horizon}/{q}/{index}",
                    track,
                    model,
                    scope,
                    region,
                    q,
                    horizon,
                    as_of,
                    target_q,
                    label_end,
                    label_release,
                    f"fixture-target-{target_q}",
                    "fixture-only",
                    target,
                    features,
                    signals if model == "ML-03" else None,
                    synthetic=True,
                )
            )
    return output
