"""M01 read routes. A missing release is never inferred from an unfiltered Mart."""

from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from math import isfinite
from secrets import token_urlsafe
from time import monotonic
from typing import Annotated, Any, cast
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy import RowMapping
from sqlalchemy.exc import SQLAlchemyError

from .observation_contract import (
    BoundaryAsset,
    BoundaryAssets,
    Detail,
    DetailQuery,
    DistrictForecastQuery,
    EstimateRequest,
    ForecastResponse,
    LayerQuery,
    MapEntry,
    MapMetrics,
    MapObject,
    MapObjects,
    Metric,
    ObjectsQuery,
    PropertyType,
    RegionalForecastQuery,
    SalesQuery,
    SpatialQuery,
    SubjectId,
    SubjectKind,
    WithheldEstimate,
    WithheldForecast,
    WithheldSales,
)
from .observation_store import ObservationStore, present_metric, present_subject
from .regions import CACHE_CONTROL, CACHE_SCHEMA, Error, RegionRoute, error, invalid_request

HOME = {"transaction_count", "median_price_per_sqm_krw"}
TRADE = {
    "estimated_sales_krw",
    "store_count",
    "opening_store_count",
    "closing_store_count",
    "opening_rate",
    "closing_rate",
}
INDUSTRIES = {"CS100001", "CS200028", "CS100010"}
ERRORS: dict[int | str, dict[str, Any]] = {
    s: {"model": Error, "headers": CACHE_SCHEMA} for s in (404, 409, 422, 500, 503)
}


def _quarter_index(period: str) -> int:
    return int(period[:4]) * 4 + int(period[-1]) - 1


def _date(idx: int) -> date:
    y, q = divmod(idx, 4)
    return date(y, q * 3 + 1, 1)


def _quarter(idx: int) -> str:
    y, q = divmod(idx, 4)
    return f"{y:04}Q{q + 1}"


def _unavailable() -> JSONResponse:
    return error(503, "SERVICE_UNAVAILABLE", "검증된 게시 자료가 준비되지 않았습니다.")


def _unknown() -> JSONResponse:
    return error(404, "RESOURCE_NOT_FOUND", "요청한 대상 또는 경계 버전이 없습니다.")


def _stale() -> JSONResponse:
    return error(409, "CONTEXT_STALE", "게시 문맥이 변경되었습니다. 처음부터 다시 조회해 주세요.")


def _boundary() -> JSONResponse:
    return error(409, "BOUNDARY_VERSION_MISMATCH", "호환되는 경계 또는 공간 기준이 없습니다.")


@dataclass(frozen=True)
class MapContext:
    period: str
    kind: str
    version: str
    publications: frozenset[int]
    metric: str | None = None
    property_type: PropertyType | None = None
    industry_code: str | None = None
    subject_id: int | None = None


@dataclass(frozen=True)
class ObjectCursor:
    scope: tuple[object, ...]
    digest: str
    offset: int


class Tokens[T]:
    def __init__(self) -> None:
        self.values: OrderedDict[str, tuple[float, T]] = OrderedDict()

    def save(self, value: T) -> str:
        key = token_urlsafe(24)
        self.values[key] = (monotonic() + 900, value)
        if len(self.values) > 2048:
            self.values.popitem(last=False)
        return key

    def get(self, key: str) -> T | None:
        entry = self.values.get(key)
        return entry[1] if entry is not None and monotonic() < entry[0] else None


def _pubs(rows: Iterable[RowMapping]) -> frozenset[int]:
    return frozenset(int(r["publication_id"]) for r in rows)


def _series(rows: list[Metric], start: int, end: int) -> list[Metric]:
    keys = {
        (m["metric_code"], m.get("industry_code", ""), m.get("property_type", "")): m for m in rows
    }
    actual = {
        (m["period"], m["metric_code"], m.get("industry_code", ""), m.get("property_type", "")): m
        for m in rows
    }
    result: list[Metric] = []
    for idx in range(start, end + 1):
        quarter = _quarter(idx)
        for key, seed in sorted(keys.items()):
            point = actual.get((quarter, *key))
            if point is None:
                point = cast(
                    Metric,
                    {
                        **seed,
                        "period": quarter,
                        "period_status": "UNKNOWN",
                        "value": None,
                        "value_status": "MISSING",
                        "missing_reason": "NOT_PUBLISHED",
                        "source_keys": [],
                        "sample_count": None,
                        "lineage": None,
                    },
                )
            result.append(point)
    return result


def create_observation_router(repo: ObservationStore) -> APIRouter:
    router = APIRouter(prefix="/api/v1", route_class=RegionRoute, responses=ERRORS)
    contexts = Tokens[MapContext]()
    cursors = Tokens[ObjectCursor]()

    async def context_current(context: MapContext) -> bool:
        quarter = _date(_quarter_index(context.period))
        rows = await repo.metrics(quarter, quarter, context.kind, subject_id=context.subject_id)
        if context.metric is not None:
            return (
                _pubs(
                    row
                    for row in rows
                    if (
                        row["metric_code"],
                        row["property_type"],
                        row["industry_code"],
                        row["boundary_version"],
                    )
                    == (
                        context.metric,
                        context.property_type,
                        context.industry_code,
                        context.version,
                    )
                )
                == context.publications
            )
        subjects = await repo.subjects(quarter, context.kind, context.subject_id)
        return (
            _pubs(row for row in rows if row["boundary_version"] == context.version)
            | _pubs(row for row in subjects if row["boundary_version"] == context.version)
        ) == context.publications

    @router.get(
        "/map/metrics",
        operation_id="getMapMetrics",
        response_model=MapMetrics,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def map_metrics(
        query: Annotated[LayerQuery, Query()], response: Response
    ) -> MapMetrics | JSONResponse:
        metric, kind, property_type, industry = (
            query.metric,
            query.level,
            query.property_type,
            query.industry_code,
        )
        if metric in {"price_change_forecast", "decline_forecast"}:
            if (
                query.horizon is None
                or (
                    metric == "price_change_forecast"
                    and (kind != "ADMIN_DONG" or property_type is None or industry is not None)
                )
                or (
                    metric == "decline_forecast"
                    and (
                        kind != "COMMERCIAL_DISTRICT"
                        or industry is None
                        or property_type is not None
                    )
                )
            ):
                return invalid_request()
            return (
                _unavailable()
            )  # No result read or model host exists without approved publication support.
        if query.horizon is not None:
            return invalid_request()
        if metric in HOME:
            if (
                kind not in {"ADMIN_DONG", "DISTRICT"}
                or property_type is None
                or industry is not None
            ):
                return invalid_request()
            if kind == "DISTRICT" or property_type != "APARTMENT":
                return _unavailable()
        elif metric in TRADE:
            if (
                kind not in {"ADMIN_DONG", "COMMERCIAL_DISTRICT"}
                or industry is None
                or property_type is not None
            ):
                return invalid_request()
            if industry not in INDUSTRIES:
                return _unavailable()
        else:
            return invalid_request()
        if query.spatial_basis == "HARMONIZED":
            return _boundary()
        start = _date(_quarter_index(query.period))

        async def load() -> list[RowMapping]:
            return [
                r
                for r in await repo.metrics(start, start, kind)
                if (r["metric_code"], r["property_type"], r["industry_code"])
                == (metric, property_type, industry)
            ]

        try:
            rows = await load()
            if not rows:
                return _unavailable()
            versions = {str(r["boundary_version"]) for r in rows}
            if len(versions) != 1:
                return _boundary()
            version = versions.pop()
            if query.boundary_version is not None and query.boundary_version != version:
                return (
                    _boundary()
                    if query.boundary_version in await repo.boundary_versions()
                    else _unknown()
                )
            mapped = [r for r in rows if r["feature_id"] is not None]
            if not mapped or len({r["subject_id"] for r in mapped}) != len(mapped):
                return _unavailable()
            entries = [
                MapEntry(
                    subject_id=str(r["subject_id"]),
                    feature_id=str(r["feature_id"]),
                    metric=present_metric(r),
                )
                for r in mapped
            ]
            if await load() != rows:
                return _stale()
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        context = contexts.save(
            MapContext(query.period, kind, version, _pubs(rows), metric, property_type, industry)
        )
        response.headers.update(CACHE_CONTROL)
        return MapMetrics(
            period=query.period,
            metric_code=metric,
            spatial_basis="HISTORICAL",
            boundary_version=version,
            context=context,
            entries=entries,
        )

    @router.get(
        "/subjects/{kind}/{id}",
        operation_id="getSubjectDetail",
        response_model=Detail,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def subject_detail(
        kind: SubjectKind, id: SubjectId, query: Annotated[DetailQuery, Query()], response: Response
    ) -> Detail | JSONResponse:
        idx = _quarter_index(query.period)
        lower = _quarter_index(query.from_period) if query.from_period else max(4, idx - 7)
        if not 0 <= idx - lower < 24 or (query.view == "summary" and query.from_period is not None):
            return invalid_request()
        if (kind == "COMMERCIAL_DISTRICT" and query.property_type is not None) or (
            kind in {"PROPERTY", "DISTRICT"} and query.industry_code is not None
        ):
            return invalid_request()
        if query.spatial_basis == "HARMONIZED":
            return _boundary()
        context = contexts.get(query.context) if query.context else None
        basis = query.boundary_version
        if query.context is not None:
            if context is None or (context.period, context.kind) != (query.period, kind):
                return _stale()
            if (
                basis is not None
                and basis != context.version
                or (
                    context.property_type is not None
                    and query.property_type not in (None, context.property_type)
                )
                or (
                    context.industry_code is not None
                    and query.industry_code not in (None, context.industry_code)
                )
            ):
                return _stale()
            basis = context.version
        if (
            kind == "PROPERTY"
            or query.property_type not in {None, "APARTMENT"}
            or (query.industry_code is not None and query.industry_code not in INDUSTRIES)
        ):
            return _unavailable()
        current_date = _date(idx)
        try:
            subjects = await repo.subjects(current_date, kind)
            if not subjects:
                return _unavailable()
            matches = [r for r in subjects if str(r["subject_id"]) == id]
            if not matches:
                return _unknown()
            matches = [r for r in matches if basis is None or r["boundary_version"] == basis]
            if len(matches) != 1:
                return _boundary()
            subject = matches[0]
            version = str(subject["boundary_version"])
            if context is not None and context.subject_id not in (None, int(id)):
                return _stale()
            start = current_date if query.view == "summary" else _date(lower)
            rows = await repo.metrics(start, current_date, kind, subject_id=int(id))
            rows_to_show = [
                r
                for r in rows
                if (
                    (
                        query.property_type is None
                        or r["property_type"] in (None, query.property_type)
                    )
                    and (
                        query.industry_code is None
                        or r["industry_code"] in (None, query.industry_code)
                    )
                    and r["boundary_version"] == version
                )
            ]
            # Historical boundaries are never silently harmonized to the selected subject/version.
            converted = [present_metric(r) for r in rows_to_show]
            summary = [m for m in converted if m["period"] == query.period]
            series = _series(converted, lower, idx) if query.view == "detail" else []
            if (
                await repo.metrics(start, current_date, kind, subject_id=int(id)) != rows
                or (subject not in await repo.subjects(current_date, kind, int(id)))
                or (context is not None and not await context_current(context))
            ):
                return _stale()
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        response.headers.update(CACHE_CONTROL)
        return Detail(
            subject=present_subject(subject),
            period=query.period,
            view=query.view,
            context=query.context
            or contexts.save(
                MapContext(
                    query.period,
                    kind,
                    version,
                    _pubs(
                        r
                        for r in rows
                        if r["start_date"] == current_date and r["boundary_version"] == version
                    )
                    | _pubs([subject]),
                    subject_id=int(id),
                )
            ),
            metrics=summary,
            series=series,
            cross_market=[],
        )

    @router.get(
        "/map/boundary-assets",
        operation_id="listBoundaryAssets",
        response_model=BoundaryAssets,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def boundary_assets(
        query: Annotated[SpatialQuery, Query()], response: Response
    ) -> BoundaryAssets | JSONResponse:
        if query.spatial_basis == "HARMONIZED":
            return _boundary()
        try:
            start = _date(_quarter_index(query.period))
            assets = await repo.assets(start)
            if not assets:
                return _unavailable()
            matched = [
                r
                for r in assets
                if query.boundary_version is None or r["boundary_version"] == query.boundary_version
            ]
            if not matched:
                return (
                    _boundary()
                    if query.boundary_version in await repo.boundary_versions()
                    else _unknown()
                )
            items = [
                BoundaryAsset(
                    boundary_version=r["boundary_version"],
                    level=r["region_type"],
                    href=r["href"],
                    spatial_basis="HISTORICAL",
                )
                for r in matched
            ]
            if await repo.assets(start) != assets:
                return _stale()
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        response.headers.update(CACHE_CONTROL)
        return BoundaryAssets(items=items)

    @router.get(
        "/map/objects",
        operation_id="listMapObjects",
        response_model=MapObjects,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def map_objects(
        query: Annotated[ObjectsQuery, Query()], response: Response
    ) -> MapObjects | JSONResponse:
        try:
            bbox = tuple(float(v) for v in query.bbox.split(","))
            w, s, e, n = bbox
        except ValueError:
            return invalid_request()
        if not all(isfinite(v) for v in bbox) or not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            return invalid_request()
        if query.layer == "PROPERTY":
            return invalid_request() if query.industry_code is not None else _unavailable()
        if query.property_type is not None:
            return invalid_request()
        if query.industry_code is not None:
            # The current marker catalog has no verified per-industry coverage.
            return _unavailable()
        scope = (bbox, query.zoom, query.boundary_version, query.layer, query.limit)
        state = cursors.get(query.cursor) if query.cursor is not None else None
        if query.cursor is not None and (state is None or state.scope != scope):
            return error(422, "CURSOR_SCOPE_MISMATCH", "현재 필터의 페이지 커서가 아닙니다.")
        try:
            if query.boundary_version not in await repo.marker_versions():
                return _unavailable()
            rows = await repo.markers(query.boundary_version, (w, s, e, n))
            fingerprint = sha256(repr([tuple(r.values()) for r in rows]).encode()).hexdigest()
            if state is not None and state.digest != fingerprint:
                return _stale()
            start = state.offset if state is not None else 0
            end = start + query.limit
            features = [
                MapObject(
                    type="Feature",
                    id=r["feature_id"],
                    geometry={"type": "Point", "coordinates": (r["longitude"], r["latitude"])},
                    properties={
                        "subject_id": str(r["subject_id"]),
                        "kind": "COMMERCIAL_DISTRICT",
                        "name": r["display_name"],
                        "feature_id": r["feature_id"],
                    },
                )
                for r in rows[start:end]
            ]
            if await repo.markers(query.boundary_version, (w, s, e, n)) != rows or (
                query.boundary_version not in await repo.marker_versions()
            ):
                return _stale()
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        response.headers.update(CACHE_CONTROL)
        return MapObjects(
            type="FeatureCollection",
            boundary_version=query.boundary_version,
            spatial_basis="HISTORICAL",
            features=features,
            next_cursor=cursors.save(ObjectCursor(scope, fingerprint, end))
            if len(rows) > end
            else None,
        )

    @router.get(
        "/subjects/{kind}/{id}/sales",
        operation_id="listSubjectSales",
        response_model=WithheldSales,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def sales(
        kind: SubjectKind, id: SubjectId, query: Annotated[SalesQuery, Query()], response: Response
    ) -> WithheldSales | JSONResponse:
        if kind not in {"ADMIN_DONG", "PROPERTY"}:
            return invalid_request()
        if query.cursor is not None:
            return error(422, "CURSOR_SCOPE_MISMATCH", "현재 필터의 페이지 커서가 아닙니다.")
        if kind == "PROPERTY" or query.property_type not in {None, "APARTMENT"}:
            return _unavailable()
        basis = contexts.get(query.context) if query.context is not None else None
        if query.context is not None and (
            basis is None or (basis.period, basis.kind) != (query.period, kind)
        ):
            return _stale()
        try:
            regions = await repo.subjects(_date(_quarter_index(query.period)), kind)
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        if not regions:
            return _unavailable()
        rows = [r for r in regions if str(r["subject_id"]) == id]
        if not rows:
            return _unknown()
        try:
            if basis is not None and (
                rows[0]["boundary_version"] != basis.version
                or basis.subject_id not in (None, int(id))
                or not await context_current(basis)
            ):
                return _stale()
            metrics = (
                await repo.metrics(
                    _date(_quarter_index(query.period)),
                    _date(_quarter_index(query.period)),
                    kind,
                    subject_id=int(id),
                )
                if basis is None
                else []
            )
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        response.headers.update(CACHE_CONTROL)
        return WithheldSales(
            period=query.period,
            items=[],
            next_cursor=None,
            availability="WITHHELD",
            reason="DATA_UNAVAILABLE",
            context=query.context
            or contexts.save(
                MapContext(
                    query.period,
                    kind,
                    rows[0]["boundary_version"],
                    _pubs(rows)
                    | _pubs(
                        r for r in metrics if r["boundary_version"] == rows[0]["boundary_version"]
                    ),
                    subject_id=int(id),
                )
            ),
        )

    async def withheld_forecasts(
        id: str,
        period: str,
        horizons: Iterable[int],
        response: Response,
        *,
        kind: SubjectKind,
        context: str | None,
        property_type: PropertyType | None = None,
        industry_scope: str | None = None,
    ) -> ForecastResponse | JSONResponse:
        idx = _quarter_index(period)
        if max(horizons) + idx > _quarter_index("9999Q4"):
            return invalid_request()
        active = None
        if context is not None:
            active = contexts.get(context)
            if active is None or (active.period, active.kind) != (period, kind):
                return _stale()
        try:
            if context is not None and (
                active is None
                or active.subject_id not in (None, int(id))
                or not await context_current(active)
            ):
                return _stale()
            rows = await repo.subjects(_date(idx), kind)
        except (SQLAlchemyError, TimeoutError, OSError):
            return _unavailable()
        if not rows:
            return _unavailable()
        if not any(str(r["subject_id"]) == id for r in rows):
            return _unknown()
        items: list[WithheldForecast] = []
        for horizon in horizons:
            item: WithheldForecast = {
                "task": "ML-02" if kind == "ADMIN_DONG" else "ML-03",
                "origin_period": period,
                "target_period": _quarter(idx + horizon),
                "horizon": horizon,
                "publication_status": "WITHHELD",
                "reason": "MODEL_NOT_APPROVED",
            }
            if kind == "ADMIN_DONG":
                item["property_type"] = property_type or "APARTMENT"
            else:
                item["industry_scope"] = cast(str, industry_scope)
            items.append(item)
        response.headers.update(CACHE_CONTROL)
        return ForecastResponse(subject_id=id, items=items)

    @router.get(
        "/regions/{id}/price-forecasts",
        operation_id="getRegionalForecasts",
        response_model=ForecastResponse,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def price_forecasts(
        id: SubjectId, query: Annotated[RegionalForecastQuery, Query()], response: Response
    ) -> ForecastResponse | JSONResponse:
        return await withheld_forecasts(
            id,
            query.period,
            [query.horizon] if query.horizon else range(1, 5),
            response,
            kind="ADMIN_DONG",
            context=query.context,
            property_type=query.property_type,
        )

    @router.get(
        "/commercial-districts/{id}/decline-forecasts",
        operation_id="getDistrictForecasts",
        response_model=ForecastResponse,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def decline_forecasts(
        id: SubjectId, query: Annotated[DistrictForecastQuery, Query()], response: Response
    ) -> ForecastResponse | JSONResponse:
        return await withheld_forecasts(
            id,
            query.period,
            [query.horizon] if query.horizon else range(1, 5),
            response,
            kind="COMMERCIAL_DISTRICT",
            context=query.context,
            industry_scope=query.industry_scope,
        )

    @router.post(
        "/estimates/sale-price",
        operation_id="estimateSalePrice",
        response_model=WithheldEstimate,
        responses={200: {"headers": CACHE_SCHEMA}},
    )
    async def estimate(
        query: EstimateRequest, response: Response
    ) -> WithheldEstimate | JSONResponse:
        today = datetime.now(ZoneInfo("Asia/Seoul")).date()
        if query.construction_year > today.year:
            return invalid_request()
        response.headers.update(CACHE_CONTROL)
        return WithheldEstimate(
            task="ML-01",
            property_type=query.property_type,
            publication_status="WITHHELD",
            reason="MODEL_NOT_APPROVED",
        )

    return router
