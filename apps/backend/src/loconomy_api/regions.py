from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from logging import getLogger
from secrets import token_urlsafe
from time import monotonic
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy.exc import SQLAlchemyError

type Version = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$")]
type NonEmpty = Annotated[str, StringConstraints(min_length=1)]
type Cursor = Annotated[str, StringConstraints(min_length=1, max_length=512)]
type Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
type Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
type ErrorCode = Literal[
    "INVALID_REQUEST",
    "CURSOR_SCOPE_MISMATCH",
    "RESOURCE_NOT_FOUND",
    "CONTEXT_STALE",
    "BOUNDARY_VERSION_MISMATCH",
    "SERVICE_UNAVAILABLE",
    "INTERNAL_ERROR",
]

LOGGER = getLogger(__name__)

CACHE_CONTROL = {"Cache-Control": "no-store"}
CACHE_SCHEMA = {"Cache-Control": {"schema": {"type": "string", "const": "no-store"}}}


class RegionQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    period: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}Q[1-4]$")]
    boundary_version: Version | None = None
    limit: int = Field(default=30, ge=1, le=100)
    cursor: Cursor | None = None

    @field_validator("period")
    @classmethod
    def require_calendar_year(cls, period: str) -> str:
        if period.startswith("0000"):
            raise ValueError("year zero is not a calendar year")
        return period


class RegionItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    subject_id: Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,18}$")]
    kind: Literal["DISTRICT", "ADMIN_DONG"]
    name: NonEmpty
    district_name: NonEmpty | None
    position: tuple[Longitude, Latitude] | None
    feature_id: Version | None


class RegionSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[RegionItem]
    boundary_version: Version
    next_cursor: Cursor | None


class Error(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: NonEmpty
    request_id: NonEmpty


@dataclass(frozen=True)
class RegionSnapshot:
    """Internal read model. The provider must return only an approved, immutable snapshot."""

    version: str
    known_versions: frozenset[str]
    items: tuple[RegionItem, ...]
    publication_id: int | None = None
    is_current: Callable[[], Awaitable[bool]] | None = None


type RegionReader = Callable[[str], Awaitable[RegionSnapshot | None]]


@dataclass(frozen=True)
class SearchScope:
    term: str
    period: str
    boundary: str | None
    limit: int


@dataclass(frozen=True)
class CursorState:
    scope: SearchScope
    version: str
    offset: int
    publication_id: int | None
    expires_at: float


def error(status: int, code: ErrorCode, message: str) -> JSONResponse:
    body = Error(code=code, message=message, request_id=uuid4().hex)
    return JSONResponse(body.model_dump(), status_code=status, headers=CACHE_CONTROL)


def invalid_request() -> JSONResponse:
    return error(422, "INVALID_REQUEST", "검색 필터를 확인해 주세요.")


class RegionRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        base = super().get_route_handler()

        async def handler(request: Request) -> Response:
            # FastAPI otherwise silently accepts the last value of repeated scalar query keys.
            if len(request.query_params.multi_items()) != len(request.query_params):
                return invalid_request()
            try:
                return await base(request)
            except RequestValidationError:
                return invalid_request()
            except Exception as exc:
                LOGGER.error("Region search failed (%s)", type(exc).__name__)
                return error(500, "INTERNAL_ERROR", "검색 요청을 처리할 수 없습니다.")

        return handler


def rank(items: tuple[RegionItem, ...], term: str) -> list[RegionItem]:
    pairs = [(item.name.casefold(), item) for item in items]
    hits = [(key, item) for key, item in pairs if term in key]
    hits.sort(
        key=lambda pair: (
            0 if pair[0] == term else 1 if pair[0].startswith(term) else 2,
            pair[0],
            int(pair[1].subject_id),
        )
    )
    return [item for _, item in hits]


def create_region_router(reader: RegionReader | None) -> APIRouter:
    router = APIRouter(prefix="/api/v1", route_class=RegionRoute)
    cursors: OrderedDict[str, CursorState] = OrderedDict()

    @router.get(
        "/regions/search",
        operation_id="searchRegions",
        summary="자치구·행정동 이름 검색",
        response_model=RegionSearch,
        responses={
            200: {"headers": CACHE_SCHEMA},
            **{s: {"model": Error, "headers": CACHE_SCHEMA} for s in (404, 409, 422, 500, 503)},
        },
    )
    async def search_regions(
        query: Annotated[RegionQuery, Query()],
        response: Response,
    ) -> RegionSearch | JSONResponse:
        scope = SearchScope(query.q.casefold(), query.period, query.boundary_version, query.limit)
        state = None
        if query.cursor is not None:
            state = cursors.get(query.cursor)
            if state is None or state.scope != scope:
                return error(422, "CURSOR_SCOPE_MISMATCH", "현재 필터의 페이지 커서가 아닙니다.")
            if state.expires_at <= monotonic():
                return error(409, "CONTEXT_STALE", "검색 결과를 처음부터 다시 조회해 주세요.")

        try:
            snapshot = await reader(query.period) if reader is not None else None
        except (SQLAlchemyError, TimeoutError, OSError):
            snapshot = None
        if snapshot is None:
            return error(503, "SERVICE_UNAVAILABLE", "검증된 지역 검색 자료가 준비되지 않았습니다.")
        if state is not None and (state.version, state.publication_id) != (
            snapshot.version, snapshot.publication_id,
        ):
            return error(409, "CONTEXT_STALE", "검색 결과가 변경되었습니다. 다시 조회해 주세요.")
        if query.boundary_version is not None and query.boundary_version != snapshot.version:
            if query.boundary_version not in snapshot.known_versions:
                return error(404, "RESOURCE_NOT_FOUND", "요청한 경계 버전이 없습니다.")
            return error(409, "BOUNDARY_VERSION_MISMATCH", "호환되는 경계 버전이 없습니다.")

        offset = state.offset if state is not None else 0
        matches = rank(snapshot.items, scope.term)
        end = offset + query.limit
        if snapshot.is_current is not None:
            try:
                current = await snapshot.is_current()
            except (SQLAlchemyError, TimeoutError, OSError):
                current = False
            if not current:
                return error(503, "SERVICE_UNAVAILABLE", "검색 자료의 현재 게시 상태를 확인할 수 없습니다.")
        next_cursor = None
        if end < len(matches):
            next_cursor = token_urlsafe(24)
            cursors[next_cursor] = CursorState(
                scope, snapshot.version, end, snapshot.publication_id, monotonic() + 900,
            )
            if len(cursors) > 2048:
                cursors.popitem(last=False)

        response.headers.update(CACHE_CONTROL)
        return RegionSearch(
            items=matches[offset:end],
            boundary_version=snapshot.version,
            next_cursor=next_cursor,
        )

    return router
