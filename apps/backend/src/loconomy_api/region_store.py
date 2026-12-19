"""Only the curated, currently published read view is visible to the API role."""

from datetime import date
from typing import Literal, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from .regions import RegionItem, RegionReader, RegionSnapshot

_VIEW = "public.published_region_search"
_READ = text(f"""
    WITH published AS MATERIALIZED (SELECT * FROM {_VIEW})
    SELECT publication_id,boundary_version,region_id,region_type,display_name,longitude,latitude,
           CASE WHEN row_number() OVER (ORDER BY region_id)=1 THEN
               ARRAY(SELECT DISTINCT boundary_version FROM published) END AS known
    FROM published WHERE start_date=:start ORDER BY region_id
""")
_CHECK = text(f"""
    SELECT EXISTS (SELECT FROM {_VIEW}
                   WHERE start_date=:start AND publication_id=:pub AND boundary_version=:version)
""")


def postgis_region_reader(engine: AsyncEngine) -> RegionReader:
    async def read(period: str) -> RegionSnapshot | None:
        start = date(int(period[:4]), (int(period[-1]) - 1) * 3 + 1, 1)
        async with engine.connect() as conn:
            rows = (await conn.execute(_READ, {"start": start})).mappings().all()
        if not rows:
            return None
        first = rows[0]
        pub, version = int(first["publication_id"]), str(first["boundary_version"])

        async def is_current() -> bool:
            async with engine.connect() as conn:
                return bool(
                    (
                        await conn.execute(
                            _CHECK,
                            {"start": start, "pub": pub, "version": version},
                        )
                    ).scalar_one()
                )

        items = tuple(
            RegionItem(
                subject_id=str(row["region_id"]),
                kind=cast(Literal["DISTRICT", "ADMIN_DONG"], row["region_type"]),
                name=row["display_name"],
                district_name=None,
                feature_id=None,
                position=(row["longitude"], row["latitude"])
                if row["longitude"] is not None
                else None,
            )
            for row in rows
        )
        return RegionSnapshot(version, frozenset(first["known"]), items, pub, is_current)

    return read
