"""Collect four bounded monthly ECOS series without writing credentials."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import quote

from dotenv import dotenv_values
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "task-002-r1"
MANIFEST = ROOT / "data" / "manifests" / "task-002-r1-ecos.json"
KST = timezone(timedelta(hours=9))
SERIES = {
    "E-BASE": ("722Y001", "0101000"),
    "E-MORT": ("121Y006", "BECBLA0302"),
    "E-CPI": ("901Y009", "0"),
    "E-CCSI": ("511Y002", "FME", "99988"),
}
ENDPOINT = "https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/100/{table}/M/202101/202612/{items}"


def utc_kst():
    return datetime.now(KST).isoformat(timespec="seconds")


def collect():
    key = dotenv_values(ROOT / ".env", interpolate=False).get("ECOS_API_KEY")
    if not key:
        raise SystemExit("ECOS_API_KEY missing")
    RAW.mkdir(parents=True, exist_ok=True)
    run = datetime.now(KST).strftime("%Y%m%dT%H%M%S%f")
    reports = []

    with requests.Session() as client:
        for series, (table, *items) in SERIES.items():
            template = ENDPOINT.format(key="{redacted}", table=table, items="/".join(items))
            report = {
                "source_id": series, "url_template": template, "method": "GET",
                "parameters": {"table": table, "items": items, "periodicity": "M",
                               "start": "202101", "end": "202612", "rows": [1, 100]},
                "checked_at": utc_kst(), "series": series, "credential_present": True,
            }
            reports.append(report)
            try:
                with client.get(template.replace("{redacted}", quote(key, safe="")), timeout=(8, 25),
                                allow_redirects=False, stream=True) as response:
                    report["http_status"] = response.status_code
                    if response.status_code != 200:
                        continue
                    data = response.raw.read(256_001, decode_content=True)
            except requests.RequestException as exc:
                report["transport_failure"] = type(exc).__name__
                continue
            if len(data) > 256_000 or key.encode() in data or quote(key, safe="").encode() in data:
                report["response_guard"] = "size_or_secret"
                continue
            try:
                payload = json.loads(data)
            except (ValueError, UnicodeError):
                report["response_guard"] = "invalid_json"
                continue
            result = payload.get("RESULT", {})
            detail = payload.get("StatisticSearch", {})
            rows = detail.get("row", [])
            report.update({
                "api_code": result.get("CODE") if result else None,
                "reported_rows": detail.get("list_total_count"),
                "returned_rows": len(rows), "fields": list(rows[0]) if rows else [],
                "authenticated_data_returned": bool(rows),
            })
            if not rows:
                continue
            recorded = utc_kst()
            name = RAW / f"ecos-{series.lower()}-{run}.json"
            with name.open("xb") as handle:
                handle.write(data)
            report.update({
                "path": name.relative_to(ROOT).as_posix(), "collected_at": recorded,
                "size_bytes": len(data), "sha256": sha256(data).hexdigest(), "published_at": None,
            })

    manifest = {"credential_environment_variable": "ECOS_API_KEY", "checked_at": utc_kst(),
                "files": [report for report in reports if "path" in report], "requests": reports}
    with MANIFEST.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    for report in reports:
        print(report["series"], report.get("http_status"), report.get("api_code"),
              report.get("returned_rows"), report.get("transport_failure"))


if __name__ == "__main__":
    # Exception messages from HTTP libraries can contain the request URL.
    try:
        collect()
    except Exception as error:
        raise SystemExit(f"ECOS collection failed: {type(error).__name__}") from None
