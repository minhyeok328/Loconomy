"""The implemented M01 subset of the approved REST response contracts."""

from datetime import datetime
from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from .regions import Cursor, Latitude, Longitude, Version

type SubjectKind = Literal["DISTRICT", "ADMIN_DONG", "COMMERCIAL_DISTRICT", "PROPERTY"]
type SpatialBasis = Literal["HISTORICAL", "HARMONIZED"]
type PropertyType = Literal["APARTMENT", "OFFICETEL", "ROW_MULTIFAMILY"]
type Horizon = Annotated[int, Field(ge=1, le=4)]
type Context = Annotated[str, StringConstraints(min_length=1, max_length=512)]


def valid_quarter(value: str) -> str:
    if value.startswith("0000"):
        raise ValueError("year zero")
    return value


def valid_bigint(value: str) -> str:
    if int(value) > 9223372036854775807:
        raise ValueError("id exceeds bigint")
    return value


type Quarter = Annotated[
    str, StringConstraints(pattern=r"^[0-9]{4}Q[1-4]$"), AfterValidator(valid_quarter)
]
type SubjectId = Annotated[
    str, StringConstraints(pattern=r"^[1-9][0-9]{0,18}$"), AfterValidator(valid_bigint)
]
type PositiveArea = Annotated[
    str,
    StringConstraints(
        max_length=80,
        pattern=r"^([1-9][0-9]*(\.[0-9]+)?|0\.[0-9]*[1-9][0-9]*)$",
    ),
]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PeriodQuery(Filters):
    period: Quarter


class SpatialQuery(PeriodQuery):
    boundary_version: Version | None = None
    spatial_basis: SpatialBasis | None = None


class LayerQuery(SpatialQuery):
    level: Literal["DISTRICT", "ADMIN_DONG", "COMMERCIAL_DISTRICT"]
    metric: Annotated[
        str, StringConstraints(pattern=r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$", max_length=96)
    ]
    property_type: PropertyType | None = None
    industry_code: Version | None = None
    horizon: Horizon | None = None


class DetailQuery(SpatialQuery):
    property_type: PropertyType | None = None
    industry_code: Version | None = None
    context: Context | None = None
    view: Literal["summary", "detail"] = "detail"
    from_period: Quarter | None = None


class SalesQuery(PeriodQuery):
    property_type: PropertyType | None = None
    context: Context | None = None
    limit: int = Field(default=30, ge=1, le=100)
    cursor: Cursor | None = None


class ObjectsQuery(Filters):
    bbox: Annotated[str, StringConstraints(max_length=100)]
    zoom: float = Field(ge=0, le=24, allow_inf_nan=False)
    boundary_version: Version
    layer: Literal["PROPERTY", "COMMERCIAL_DISTRICT"]
    property_type: PropertyType | None = None
    industry_code: Version | None = None
    limit: int = Field(default=30, ge=1, le=100)
    cursor: Cursor | None = None


class RegionalForecastQuery(PeriodQuery):
    property_type: PropertyType | None = None
    context: Context | None = None
    horizon: Horizon | None = None


class DistrictForecastQuery(PeriodQuery):
    industry_scope: Version
    context: Context | None = None
    horizon: Horizon | None = None


class EstimateRequest(Filters):
    model_config = ConfigDict(extra="forbid", strict=True)

    property_type: PropertyType
    region_id: SubjectId
    exclusive_area_m2: PositiveArea
    floor: int = Field(ge=-999, le=999)
    construction_year: int = Field(ge=1800, le=2200)
    property_id: SubjectId | None = None


class WithheldEstimate(TypedDict):
    task: Literal["ML-01"]
    property_type: PropertyType
    publication_status: Literal["WITHHELD"]
    reason: Literal["MODEL_NOT_APPROVED"]


class WithheldForecast(TypedDict):
    task: Literal["ML-02", "ML-03"]
    property_type: NotRequired[PropertyType]
    industry_scope: NotRequired[str]
    origin_period: Quarter
    target_period: Quarter
    horizon: int
    publication_status: Literal["WITHHELD"]
    reason: Literal["MODEL_NOT_APPROVED"]


class ForecastResponse(TypedDict):
    subject_id: SubjectId
    items: list[WithheldForecast]


class Lineage(TypedDict):
    publication_id: SubjectId
    dataset_version: SubjectId
    metric_version: Version
    boundary_version: Version
    spatial_basis: Literal["HISTORICAL"]
    as_of_at: datetime
    published_at: datetime


class Metric(TypedDict):
    period: Quarter
    metric_code: str
    unit: Literal["COUNT", "KRW", "KRW/m2", "RATIO"]
    property_type: NotRequired[Literal["APARTMENT"]]
    industry_code: NotRequired[Version]
    period_status: Literal["COMPLETE", "UNKNOWN"]
    quality_flags: list[Literal["LOW_SAMPLE", "PARTIAL"]]
    sample_count: str | None
    source_keys: list[Version]
    lineage: Lineage | None
    value_status: Literal["OBSERVED", "DERIVED", "MISSING"]
    value: str | None
    missing_reason: str | None


class MapEntry(TypedDict):
    subject_id: SubjectId
    feature_id: Version
    metric: Metric


class MapMetrics(TypedDict):
    period: Quarter
    metric_code: str
    boundary_version: Version
    spatial_basis: Literal["HISTORICAL"]
    context: Context
    entries: list[MapEntry]


class Subject(TypedDict):
    subject_id: SubjectId
    kind: SubjectKind
    name: str
    location: tuple[Longitude, Latitude] | None
    geometry_status: Literal["VALID", "REPAIRED", "INVALID", "REPAIR_FAILED", "MISSING", "PENDING"]


class Detail(TypedDict):
    subject: Subject
    period: Quarter
    view: Literal["summary", "detail"]
    context: Context
    metrics: list[Metric]
    series: list[Metric]
    cross_market: list[dict[str, object]]


class BoundaryAsset(TypedDict):
    boundary_version: Version
    spatial_basis: Literal["HISTORICAL"]
    level: Literal["CITY", "DISTRICT", "ADMIN_DONG"]
    href: str


class BoundaryAssets(TypedDict):
    items: list[BoundaryAsset]


class ObjectProperties(TypedDict):
    subject_id: SubjectId
    kind: Literal["COMMERCIAL_DISTRICT"]
    name: str
    feature_id: Version


class GeoPoint(TypedDict):
    type: Literal["Point"]
    coordinates: tuple[Longitude, Latitude]


class MapObject(TypedDict):
    type: Literal["Feature"]
    id: Version
    geometry: GeoPoint
    properties: ObjectProperties


class MapObjects(TypedDict):
    type: Literal["FeatureCollection"]
    boundary_version: Version
    spatial_basis: Literal["HISTORICAL"]
    features: list[MapObject]
    next_cursor: str | None


class WithheldSales(TypedDict):
    context: Context
    period: Quarter
    items: list[dict[str, object]]
    next_cursor: None
    availability: Literal["WITHHELD"]
    reason: Literal["DATA_UNAVAILABLE"]
