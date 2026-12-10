"""TASK-002-R1 bounded public-data sample collection and structural checks."""

from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, quote_plus, unquote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = RAW / "task-002-r1" / "molit"
MANIFEST = ROOT / "data" / "manifests" / "task-002-r1-building.json"
API = "https://apis.data.go.kr/1613000"
KST = timezone(timedelta(hours=9))
MAX_RESPONSE_BYTES = 512_000


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def load_key():
    value = os.environ.get("MOLIT_SERVICE_KEY", "").strip()
    dotenv = ROOT / ".env"
    if not value and dotenv.is_file():
        for line in dotenv.read_text(encoding="utf-8-sig").splitlines():
            entry = re.match(r"^\s*(?:export\s+)?MOLIT_SERVICE_KEY\s*=\s*(.*)$", line)
            if entry:
                value = entry[1].strip().strip('"\'')
                break
    return unquote(value)


def observed_rows(raw):
    if raw.lstrip().startswith(b"{"):
        response = json.loads(raw).get("response", {})
        header = response.get("header", {})
        body = response.get("body") or {}
        items = body.get("items")
        if isinstance(items, dict):
            items = items.get("item", [])
        if isinstance(items, dict):
            items = [items]
        return str(header.get("resultCode", "")), body.get("totalCount"), items or [], "json"
    content = ET.fromstring(raw)
    code = content.findtext("./header/resultCode") or content.findtext(".//returnReasonCode")
    rows = [{field.tag: field.text for field in item} for item in content.findall("./body/items/item")]
    return code or "", content.findtext("./body/totalCount"), rows, "xml"


def read_trade_csv():
    path = RAW / "task-002" / "rt-apt-2026-seongdong.csv"
    with path.open(encoding="cp949", newline="") as source:
        rows = csv.reader(source)
        header = next(row for row in rows if {"시군구", "계약년월", "단지명"}.issubset(row))
        return [dict(zip(header, row)) for row in rows if row]


def lookup_bjdong_codes(dongs):
    result = {dong: set() for dong in dongs}
    with (RAW / "address-seoul.txt").open(encoding="cp949", errors="strict") as addresses:
        for line in addresses:
            prefix = line.split("|", 5)
            if len(prefix) >= 5 and prefix[3] == "성동구" and prefix[4] in result:
                if re.fullmatch(r"11200\d{5}", prefix[1]):
                    result[prefix[4]].add(prefix[1][-5:])
    return {dong: next(iter(codes)) for dong, codes in result.items() if len(codes) == 1}


def normalize_name(value):
    return "".join(character for character in str(value or "").casefold() if character.isalnum())


def normalize_lot(main, sub):
    try:
        return f"{int(main):04}", f"{int(sub or 0):04}"
    except (TypeError, ValueError):
        return None


def legal_dong(row):
    return row["시군구"].split(maxsplit=2)[-1]


def select_targets(trades):
    counts = Counter(
        (legal_dong(row), row["단지명"], row["본번"], row["부번"])
        for row in trades if normalize_lot(row["본번"], row["부번"])
        and not row["번지"].strip().startswith("산")
    )
    selected = []
    for candidate, count in counts.most_common():
        if any(item[0] == candidate[0] for item in selected):
            continue
        selected.append(candidate)
        if len(selected) == 3:
            break
    return selected


class Collector:
    def __init__(self, secret):
        self.secret = secret
        self.opener = build_opener(RejectRedirect())
        self.requests = (
            json.loads(MANIFEST.read_text(encoding="utf-8"))["requests"] if MANIFEST.exists() else []
        )

    def recorded(self, label):
        return next((entry for entry in self.requests if entry["request_id"] == label), None)

    def write_manifest(self):
        MANIFEST.parent.mkdir(exist_ok=True, parents=True)
        document = {"scope": "성동구 2026-11 아파트, 기존 11월 첫 주 표본의 서로 다른 세 법정동 필지",
                    "input_trade_sample": "data/raw/task-002/rt-apt-2026-seongdong.csv",
                    "requests": self.requests}
        MANIFEST.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def fetch(self, label, dataset, path, params, sample_id=None):
        prior = self.recorded(label)
        if prior is not None:
            if "path" not in prior:
                return []
            content = (ROOT / prior["path"]).read_bytes()
            if sha256(content).hexdigest() != prior["sha256"]:
                raise ValueError("Saved response fingerprint changed")
            return observed_rows(content)[2]
        url = f"{API}/{path}"
        entry = {
            "request_id": label, "sample_id": sample_id, "dataset_id": dataset,
            "method": "GET", "endpoint": url, "parameters": params,
            "authentication": "지원 서비스에 대한 기존 공유 키. 값은 기록하지 않음.",
            "requested_at": datetime.now(KST).isoformat(), "published_at": None,
        }
        self.requests.append(entry)
        if not self.secret:
            entry["status"] = "BLOCKED_NO_KEY"
            return []
        request = Request(f"{url}?{urlencode({**params, 'serviceKey': self.secret})}",
                          headers={"Accept": "application/json, application/xml, text/xml"})
        try:
            with self.opener.open(request, timeout=15) as response:
                entry["http_status"] = response.status
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                entry["status"] = "BLOCKED_SIZE_BOUND"
                return []
            secret_spellings = {self.secret, quote(self.secret, safe=""), quote_plus(self.secret)}
            if any(spelling.encode() in raw for spelling in secret_spellings):
                entry["status"] = "BLOCKED_AUTH_MATERIAL_IN_RESPONSE"
                return []
            code, total, rows, file_type = observed_rows(raw)
            entry["provider_code"] = code if re.fullmatch(r"[A-Za-z0-9_-]{1,16}", code) else None
            if code not in {"00", "000", "0", "NORMAL_SERVICE"}:
                entry["status"] = "BLOCKED_PROVIDER_REJECTED"
                return []
            target = OUT / f"{label}.{file_type}"
            OUT.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as output:
                output.write(raw)
            entry.update({
                "status": "SUCCESS" if rows else "SUCCESS_NO_ROWS",
                "collected_at": datetime.now(KST).isoformat(),
                "path": target.relative_to(ROOT).as_posix(),
                "encoding": "UTF-8", "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                "rows": len(rows), "provider_total_count": int(total) if str(total).isdigit() else None,
            })
            return rows
        except HTTPError as error:
            entry.update({"status": "BLOCKED_HTTP", "http_status": error.code})
        except (URLError, TimeoutError):
            entry["status"] = "BLOCKED_NETWORK"
        except (ET.ParseError, UnicodeError, ValueError, TypeError, AttributeError):
            entry["status"] = "BLOCKED_UNEXPECTED_RESPONSE"
        finally:
            print(label, entry.get("status", "UNEXPECTED"), entry.get("http_status", ""),
                  entry.get("provider_code", ""), entry.get("rows", ""))
            self.write_manifest()
        return []


def main():
    collector = Collector(load_key())
    trades = read_trade_csv()
    targets = select_targets(trades)
    dongs = lookup_bjdong_codes({target[0] for target in targets})
    rt = {"LAWD_CD": "11200", "DEAL_YMD": "202611", "pageNo": "1", "numOfRows": "60"}
    collector.fetch("rt-apt-detail-202611-p1", "15126468",
                    "RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev", rt)
    collector.fetch("rt-apt-basic-202611-p1", "15126469",
                    "RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade", rt)
    for i, (dong, name, main_no, sub_no) in enumerate(targets, 1):
        if dong not in dongs:
            print("No unique official legal-dong code", i)
            continue
        sample_id = f"S{i}"
        bjdong = dongs[dong]
        main, sub = normalize_lot(main_no, sub_no)
        building = {"sigunguCd": "11200", "bjdongCd": bjdong, "platGbCd": "0",
                    "bun": main, "ji": sub, "pageNo": "1", "numOfRows": "20", "_type": "json"}
        for short, call in [("title", "getBrTitleInfo"), ("recap", "getBrRecapTitleInfo"),
                            ("linked-lot", "getBrAtchJibunInfo"), ("outline", "getBrBasisOulnInfo")]:
            collector.fetch(f"building-{short}-{sample_id}", "15134735", f"BldRgstHubService/{call}",
                            building, sample_id)
        title = collector.recorded(f"building-title-{sample_id}")
        total = title.get("provider_total_count") or 0
        page_size = int(building["numOfRows"])
        for page in range(2, min(5, (total + page_size - 1) // page_size) + 1):
            collector.fetch(f"building-title-{sample_id}-p{page}", "15134735",
                            "BldRgstHubService/getBrTitleInfo",
                            {**building, "pageNo": str(page)}, sample_id)
        listing = collector.fetch(f"kapt-list-{sample_id}", "15057332",
                                  "AptListService4/getLegaldongAptList4",
                                  {"bjdCode": f"11200{bjdong}", "pageNo": "1", "numOfRows": "60"}, sample_id)
        normalized = normalize_name(name)
        matched = sorted({row["kaptCode"] for row in listing if row.get("kaptCode")
                          and normalize_name(row.get("kaptName", row.get("kaptname"))) == normalized})
        if len(matched) == 1:
            collector.fetch(f"kapt-basic-{sample_id}", "15058453",
                            "AptBasisInfoServiceV5/getAphusBassInfoV5",
                            {"kaptCode": matched[0]}, sample_id)
    collector.write_manifest()


if __name__ == "__main__":
    main()
