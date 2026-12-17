import csv
import re
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

from .contracts import INDUSTRIES

SALE_COLUMNS = {
    "estimated_sales_krw": ("당월_매출_금액", "THSMON_SELNG_AMT"),
    "estimated_sales_count": ("당월_매출_건수", "THSMON_SELNG_CO"),
}
STORE_COLUMNS = {
    "store_count": ("점포_수", "STOR_CO"),
    "similar_store_count": ("유사_업종_점포_수", "SIMILR_INDUTY_STOR_CO"),
    "franchise_store_count": ("프랜차이즈_점포_수", "FRC_STOR_CO"),
    "opening_store_count": ("개업_점포_수", "OPBIZ_STOR_CO"),
    "closing_store_count": ("폐업_점포_수", "CLSBIZ_STOR_CO"),
    "reported_opening_rate": ("개업_율", "OPBIZ_RT"),
    "reported_closing_rate": ("폐업_률", "CLSBIZ_RT"),
}


def flag(value, *, status="OBSERVED", reason="SOURCE_NULL"):
    return {"status": status, "reason": None} if value is not None else {
        "status": "MISSING", "reason": reason
    }


def field(raw: dict, *keys: str) -> str:
    for key in keys:
        if key in raw:
            return (raw[key] or "").strip()
    return ""


def number(token: str, *, integer: bool = False, nonnegative: bool = True):
    if not token:
        return None
    if not re.fullmatch(r"-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", token):
        raise ValueError("invalid numeric token")
    try:
        value = Decimal(token.replace(",", ""))
    except InvalidOperation as e:
        raise ValueError("invalid numeric token") from e
    if nonnegative and value < 0:
        raise ValueError("negative measurement requires source evidence")
    if integer:
        if value != value.to_integral_value() or abs(value) > 2**63 - 1:
            raise ValueError("out-of-range integer")
        return int(value)
    return value


def parse_quarter(token: str) -> str:
    match = re.fullmatch(r"(20\d{2})Q?([1-4])", token)
    if match is None:
        raise ValueError("invalid quarter")
    return f"{match[1]}Q{match[2]}"


def quarter_of(day: date) -> str:
    return f"{day.year}Q{(day.month - 1) // 3 + 1}"


def commercial(raw: dict, source: str, rownum: int) -> dict | None:
    kind = "AREA" if source.endswith("-AREA") else "DONG"
    industry = field(raw, "서비스_업종_코드", "SVC_INDUTY_CD")
    if not industry:
        raise ValueError("missing source industry key")
    if industry not in INDUSTRIES:
        return None
    space = field(raw, "상권_코드", "TRDAR_CD") if kind == "AREA" else field(
        raw, "행정동_코드", "ADSTRD_CD"
    )
    if not re.fullmatch(r"\d{4,12}", space):
        raise ValueError("invalid source geography key")
    sale = source.startswith("C-SALES-")
    columns = SALE_COLUMNS if sale else STORE_COLUMNS
    measurements = {}
    for metric, aliases in columns.items():
        value = number(field(raw, *aliases), integer=metric != "estimated_sales_count"
                       and not metric.endswith("_rate"))
        if metric.endswith("_rate") and value is not None:
            value /= Decimal(100)
        measurements[metric] = value
    return {
        "source": source, "source_record_key": f"row:{rownum}",
        "spatial_grain": kind, "raw_space_code": space, "industry_code": industry,
        "quarter": parse_quarter(field(raw, "기준_년분기_코드", "STDR_YYQU_CD")),
        "extra_dimension_key": "", **measurements,
        "metric_status": {k: flag(v) for k, v in measurements.items()},
    }


def transaction(raw: dict, rownum: int) -> dict:
    contract = field(raw, "계약년월")
    if not re.fullmatch(r"\d{6}", contract):
        raise ValueError("invalid contract date")
    day = date(int(contract[:4]), int(contract[4:]), int(field(raw, "계약일")))
    amount = number(field(raw, "거래금액(만원)"), integer=True)
    area = number(field(raw, "전용면적(㎡)"))
    if amount is None or not (0 < amount <= (2**63 - 1) // 10000) or area is None or area <= 0:
        raise ValueError("transaction price and area must be positive")
    cancel_col = "해제사유발생일"
    token = field(raw, cancel_col)
    if token == "-":  # MOLIT CSV placeholders observed in TASK-002.
        token = ""
    yes = field(raw, "해제여부", "거래상태").upper() in {"Y", "CANCELLED", "해제", "취소"}
    cancelled_on = None
    if token:
        if not re.fullmatch(r"\d{8}", token):
            raise ValueError("invalid cancellation date")
        cancelled_on = date(int(token[:4]), int(token[4:6]), int(token[6:8]))
        if cancelled_on < day:
            raise ValueError("cancellation predates contract")
    status = "CANCELLED" if token or yes else "ACTIVE" if cancel_col in raw else "UNKNOWN"
    return {
        "source_record_key": f"row:{rownum}",
        "raw_address": field(raw, "시군구"), "raw_parcel": field(raw, "번지"),
        "raw_region_code": field(raw, "법정동코드"),
        "raw_property_name": field(raw, "단지명"),
        "contract_date": day.isoformat(), "quarter": quarter_of(day),
        "sale_price_krw": amount * 10000, "exclusive_area_m2": area,
        "floor": number(field(raw, "층"), integer=True, nonnegative=False),
        "construction_year": number(field(raw, "건축년도"), integer=True),
        "transaction_status": status, "cancellation_date": cancelled_on.isoformat() if cancelled_on else None,
        "cancellation_evidence_ref": f"row:{rownum}:{cancel_col if token else 'explicit-status'}"
        if status == "CANCELLED" else None,
    }


@contextmanager
def source_csv(path: Path, source: str, encoding: str):
    def reader(stream):
        lines = enumerate(stream, start=1)
        for position, line in lines:
            keys = [k.strip().lstrip("\ufeff").upper() for k in next(csv.reader([line]))]
            if source == "R-APT":
                valid = {"시군구", "계약년월", "계약일", "거래금액(만원)", "전용면적(㎡)"} <= set(keys)
            else:
                sets = [
                    ("기준_년분기_코드", "STDR_YYQU_CD"),
                    ("서비스_업종_코드", "SVC_INDUTY_CD"),
                    ("상권_코드", "TRDAR_CD") if source.endswith("-AREA") else ("행정동_코드", "ADSTRD_CD"),
                ]
                columns = SALE_COLUMNS if source.startswith("C-SALES-") else STORE_COLUMNS
                valid = all(any(name in keys for name in aliases) for aliases in [
                    *sets, *columns.values()
                ])
            if valid:
                if len(set(keys)) != len(keys):
                    raise ValueError("duplicate source column")
                rows = csv.DictReader((source_line for _, source_line in lines), fieldnames=keys)
                return position, rows
            if position >= 32:
                break
        raise ValueError("source header not found")

    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            members = [item for item in archive.infolist() if item.filename.lower().endswith(".csv")
                       and not item.filename.startswith("__MACOSX/")]
            if len(members) != 1 or members[0].file_size > 512_000_000:
                raise ValueError("expected exactly one bounded CSV member")
            with archive.open(members[0]) as compressed, TextIOWrapper(compressed, encoding=encoding, newline="") as stream:
                yield reader(stream)
    else:
        with path.open(encoding=encoding, newline="") as stream:
            yield reader(stream)
