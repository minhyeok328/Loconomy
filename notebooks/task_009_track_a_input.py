import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from loconomy_etl.normalize import commercial, source_csv, transaction
from loconomy_etl.source_index import hash_file


def qi(code):
    return int(code[:4]) * 4 + int(code[-1]) - 1


def tag(q):
    return f"{q // 4}Q{q % 4 + 1}"


def numbers(a, b):
    return f"{int(a)}:{int(b or 0)}" if a.isdigit() and (not b or b.isdigit()) else ""


def address_key(row):
    if len(row) < 9 or row[2].strip() != "서울특별시":
        return None
    lot = numbers(row[7].strip(), row[8].strip())
    return (row[3].strip(), row[4].strip(), row[6].strip(), lot) if lot else None


def txn_key(row):
    address = row["raw_address"].split(maxsplit=2)
    raw = row["raw_parcel"].replace(" ", "")
    mountain = raw.startswith("산")
    a, _, b = raw.removeprefix("산").partition("-")
    lot = numbers(a, b)
    return (address[1], address[2], str(int(mountain)), lot) if len(address) == 3 and lot else None


def read_addresses(raw):
    primary, by_id, related = defaultdict(set), defaultdict(set), defaultdict(set)
    with (raw / "address-seoul.txt").open(encoding="cp949") as f:
        for line in f:
            r = line.rstrip("\r\n").split("|")
            k = address_key(r)
            if not k:
                continue
            code = r[14].strip()
            if not code.startswith("11") or not code.isdigit() or len(code) not in (8, 10):
                continue
            primary[k].add(code[:8])
            by_id[r[0], k[0]].add(code[:8])
    with (raw / "address-seoul-related-lots.txt").open(encoding="cp949") as f:
        for line in f:
            r = line.rstrip("\r\n").split("|")
            k = address_key(r)
            if k:
                related[k].update(by_id.get((r[0], k[0]), ()))
    return primary, related


def verify_sources(repo, raw, years):
    loc = repo / "data" / "manifests"
    selected = {}
    for name, source in (
        ("task-008-seoul-apt-index.json", "R-APT"),
        ("task-008-seoul-commercial-index.json", "C-SALES-DONG"),
    ):
        rows = json.loads((loc / name).read_text(encoding="utf8"))["inputs"]
        for r in rows:
            y = int(r["start"][:4])
            if r["source"] == source and y in years:
                selected[source, y] = r
    manifest = json.loads((loc / "task-002-existing.json").read_text(encoding="utf8"))
    paths = {Path(x["path"]).name: x for x in manifest["files"]}
    required = [
        *selected.values(),
        paths["address-seoul.txt"],
        paths["address-seoul-related-lots.txt"],
    ]
    if len(selected) != 2 * len(years):
        raise ValueError("missing selected year")
    for r in required:
        name = Path(r["path"]).name
        if hash_file(raw / name) != r["sha256"]:
            raise ValueError("approved source hash mismatch")
    return selected, len(required)


def build_observations(repo, raw, settings):
    years = settings["sources_years"]
    specs, n_hashes = verify_sources(repo, raw, years)
    primary, related = read_addresses(raw)
    excluded = set(settings["known_unresolved_geo_codes"])
    counts, prices, sales = {}, defaultdict(list), {}
    for y in years:
        counters = counts[str(y)] = Counter()
        for source in ("R-APT", "C-SALES-DONG"):
            spec = specs[source, y]
            with source_csv(raw / Path(spec["path"]).name, source, spec["encoding"]) as (
                header,
                reader,
            ):
                scanned = 0
                for i, row in enumerate(reader, header + 1):
                    scanned += 1
                    if source == "R-APT":
                        r = transaction(row, i)
                        if not r["contract_date"].startswith(str(y)):
                            raise ValueError("apartment row outside declared year")
                        counters[r["transaction_status"].lower()] += 1
                        if r["transaction_status"] != "ACTIVE":
                            continue
                        k = txn_key(r)
                        codes = primary.get(k) or related.get(k) or set()
                        if len(codes) != 1:
                            counters[
                                "ambiguous" if codes else "unmatched" if k else "invalid_lot"
                            ] += 1
                            continue
                        d = next(iter(codes))
                        if d in excluded:
                            counters["known_geo_unresolved"] += 1
                            continue
                        counters["single_admitted"] += 1
                        prices[d, qi(r["quarter"])].append(
                            r["sale_price_krw"] / r["exclusive_area_m2"]
                        )
                    else:
                        r = commercial(row, source, i)
                        if not r or r["industry_code"] != "CS100010":
                            continue
                        d, q = r["raw_space_code"], qi(r["quarter"])
                        if q // 4 != y:
                            raise ValueError("commercial row outside declared year")
                        if (d, q) in sales:
                            raise ValueError("duplicate coffee dong-quarter key")
                        sales[d, q] = r["estimated_sales_krw"]
                if scanned != spec["expected_rows"]:
                    raise ValueError("source completeness count mismatch")
    for b in counts.values():
        assert b["active"] == sum(
            b[k]
            for k in (
                "single_admitted",
                "ambiguous",
                "unmatched",
                "invalid_lot",
                "known_geo_unresolved",
            )
        )
    prices = {
        k: (float(median(v)), len(v))
        for k, v in prices.items()
        if len(v) >= settings["minimum_transactions_per_quarter"]
    }
    return prices, sales, dict(counts), n_hashes


if __name__ == "__main__":
    raise SystemExit("not an entry point")
