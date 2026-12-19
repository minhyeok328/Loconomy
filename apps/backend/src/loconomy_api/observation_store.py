"""Queries only published views. Mapping, asset and release checks remain database-side."""

from datetime import date
from typing import Any, Literal, cast

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncEngine

from .observation_contract import Metric, Subject

_SUBJECTS = "public.published_observed_subjects"
_METRICS = "public.published_observation_metrics"
_ASSETS = "public.published_region_assets"


class ObservationStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def _rows(self, query: str, **params: Any) -> list[RowMapping]:
        async with self.engine.connect() as conn:
            return list((await conn.execute(text(query), params)).mappings().all())

    async def subjects(
        self, start: date, kind: str, subject_id: int | None = None
    ) -> list[RowMapping]:
        by_id = " AND subject_id=:id" if subject_id is not None else ""
        return await self._rows(
            f"SELECT * FROM {_SUBJECTS} WHERE start_date=:start AND kind=:kind{by_id} "
            "ORDER BY subject_id,boundary_version",
            start=start,
            kind=kind,
            id=subject_id,
        )

    async def metrics(
        self, start: date, end: date, kind: str, *, subject_id: int | None = None
    ) -> list[RowMapping]:
        by_id = " AND subject_id=:id" if subject_id is not None else ""
        return await self._rows(
            f"SELECT * FROM {_METRICS} WHERE start_date BETWEEN :start AND :end AND kind=:kind{by_id} "
            "ORDER BY start_date,metric_code,industry_code,subject_id",
            start=start,
            end=end,
            kind=kind,
            id=subject_id,
        )

    async def assets(self, start: date) -> list[RowMapping]:
        return await self._rows(
            f"SELECT * FROM {_ASSETS} WHERE start_date=:start ORDER BY region_type,href",
            start=start,
        )

    async def boundary_versions(self) -> frozenset[str]:
        rows = await self._rows(
            f"SELECT DISTINCT boundary_version FROM {_SUBJECTS} "
            f"UNION SELECT DISTINCT boundary_version FROM {_ASSETS}"
        )
        return frozenset(str(r["boundary_version"]) for r in rows)

    async def marker_versions(self) -> frozenset[str]:
        rows = await self._rows(
            f"SELECT DISTINCT boundary_version FROM {_SUBJECTS} WHERE kind='COMMERCIAL_DISTRICT'",
        )
        return frozenset(str(r["boundary_version"]) for r in rows)

    async def markers(
        self, version: str, bbox: tuple[float, float, float, float]
    ) -> list[RowMapping]:
        west, south, east, north = bbox
        return await self._rows(
            f"""
            SELECT subject_id,display_name,feature_id,longitude,latitude,
                   array_agg(DISTINCT publication_id ORDER BY publication_id) AS publications
            FROM {_SUBJECTS} WHERE kind='COMMERCIAL_DISTRICT' AND boundary_version=:version
            AND ST_Covers(ST_MakeEnvelope(:west,:south,:east,:north,4326),
                          ST_SetSRID(ST_MakePoint(longitude,latitude),4326))
            GROUP BY subject_id,display_name,feature_id,longitude,latitude
            ORDER BY subject_id
        """,
            version=version,
            west=west,
            south=south,
            east=east,
            north=north,
        )


def present_subject(row: RowMapping) -> Subject:
    return Subject(
        subject_id=str(row["subject_id"]),
        kind=row["kind"],
        name=row["display_name"],
        geometry_status=row["geometry_status"],
        location=((row["longitude"], row["latitude"]) if row["longitude"] is not None else None),
    )


def present_metric(row: RowMapping) -> Metric:
    start: date = row["start_date"]
    period = f"{start.year:04}Q{(start.month - 1) // 3 + 1}"
    value = row["value"]
    if value is not None:
        value = str(int(value)) if row["unit"] == "COUNT" else format(value, "f")
    sample = row["sample_count"] if value is not None else None
    m = Metric(
        period=period,
        metric_code=row["metric_code"],
        unit=row["unit"],
        period_status="COMPLETE",
        quality_flags=[],
        value=value,
        value_status=row["value_status"],
        missing_reason=row["missing_reason"],
        source_keys=row["source_keys"],
        sample_count=str(sample) if sample is not None else None,
        lineage={
            "publication_id": str(row["publication_id"]),
            "dataset_version": str(row["dataset_version_id"]),
            "metric_version": row["metric_version"],
            "boundary_version": row["boundary_version"],
            "spatial_basis": "HISTORICAL",
            "as_of_at": row["as_of_at"],
            "published_at": row["effective_at"],
        },
    )
    if row["industry_code"] is not None:
        m["industry_code"] = row["industry_code"]
    if row["property_type"] is not None:
        m["property_type"] = cast(Literal["APARTMENT"], row["property_type"])
    return m
