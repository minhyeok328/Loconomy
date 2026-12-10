"""TASK-002-R1 boundary QA for the four preserved Seoul shapefiles.

Run from any directory with pyshp, Shapely, and pyproj available.
This writes aggregate results only and uses metre-based source geometry for QA.
"""

import csv
import hashlib
import json
from collections import Counter
from io import BytesIO, TextIOWrapper
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
import pyproj
import shapefile
import shapely
from shapely.geometry import shape


ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "task-002"
RETIRED_CODES = RAW.parent / "task-002-r1" / "jscode-20210701-retired.zip"
OUTPUT = ROOT / "data" / "profiling" / "task-002-r1-spatial.json"
SOURCES = {
    "S-SEOUL": ("seoul", "MEGA_CD"),
    "S-GU": ("gu", "SIGNGU_CD"),
    "S-DONG": ("admin-dong", "ADSTRD_CD"),
    "S-AREA": ("area", "TRDAR_CD"),
}
AFFECTED_DONG_CODES = {
    "11230515", "11230533", "11230536", "11680675", "11680740",
    "11740520", "11740525", "11740526",
}
FORMER_DONG_CODES = {"1123051000", "1123053500", "1174052000"}
EPSILON_M2 = 0.000001


def archive_boundaries(scope, code_field):
    path = RAW / f"commercial-{scope}-boundary.zip"
    with ZipFile(path) as archive:
        names = {Path(name).suffix.lower(): name for name in archive.namelist()}
        encoding = archive.read(names[".cpg"]).decode("ascii").strip()
        reader = shapefile.Reader(
            shp=BytesIO(archive.read(names[".shp"])),
            shx=BytesIO(archive.read(names[".shx"])),
            dbf=BytesIO(archive.read(names[".dbf"])),
            encoding=encoding,
        )
        crs = pyproj.CRS.from_wkt(archive.read(names[".prj"]).decode("ascii").strip())
    records = reader.records()
    shapes = reader.shapes()
    if len(records) != len(shapes) or len(shapes) != reader.numRecords:
        raise ValueError(f"{path.name}: SHP/DBF alignment or deletion status requires investigation")
    if crs.to_epsg() != 5181:
        raise ValueError(f"{path.name}: unexpected CRS {crs}")
    identifiers = [record[code_field].strip() for record in records]
    geometries = np.array([shape(g.__geo_interface__) for g in shapes], dtype=object)
    return path, identifiers, geometries, crs, encoding


def square_metres(area):
    return round(float(area), 6)


def relationship_metrics(identifiers, geometries):
    """Measure all candidate pairs, ignoring touches for area overlap."""
    pairs = shapely.STRtree(geometries).query(geometries, predicate="intersects")
    left, right = pairs[:, pairs[0] < pairs[1]]
    area = shapely.area(shapely.intersection(geometries[left], geometries[right]))
    equal = shapely.equals(geometries[left], geometries[right])
    overlaps = [
        (float(metres), identifiers[a], identifiers[b])
        for a, b, metres in zip(left, right, area, strict=True)
        if metres > EPSILON_M2
    ]
    largest = sorted(overlaps, reverse=True)[:5]
    return {
        "evaluated_distinct_intersecting_pairs": len(left),
        "equal_geometry_pairs": [[identifiers[a], identifiers[b]] for a, b in zip(left[equal], right[equal], strict=True)],
        "positive_area_pairs_above_epsilon": len(overlaps),
        "positive_area_pairs_at_least_1_m2": sum(item[0] >= 1 for item in overlaps),
        "positive_area_pairs_at_least_100_m2": sum(item[0] >= 100 for item in overlaps),
        "features_in_positive_area_pairs": len({code for _, a, b in overlaps for code in (a, b)}),
        "pairwise_overlap_area_m2": square_metres(sum(item[0] for item in overlaps)),
        "largest_overlap_pairs": [
            {"left_code": a, "right_code": b, "intersection_m2": square_metres(metres)}
            for metres, a, b in largest
        ],
    }


def reproject(geometries, crs):
    transformer = pyproj.Transformer.from_crs(crs, 4326, always_xy=True)
    inverse = pyproj.Transformer.from_crs(4326, crs, always_xy=True)
    geographic = shapely.transform(geometries, transformer.transform, interleaved=False)
    points = shapely.get_coordinates(geographic)
    source_points = shapely.get_coordinates(geometries)
    back_x, back_y = inverse.transform(points[:, 0], points[:, 1], errcheck=True)
    if not np.isfinite(points).all() or not np.isfinite(back_x).all() or not np.isfinite(back_y).all():
        raise ValueError("Non-finite reprojection coordinate")
    bbox = shapely.total_bounds(geographic)
    if not (126 < bbox[0] < bbox[2] < 128 and 37 < bbox[1] < bbox[3] < 38):
        raise ValueError(f"Unexpected longitude/latitude bounds {bbox.tolist()}")
    error = np.hypot(back_x - source_points[:, 0], back_y - source_points[:, 1])
    return {
        "epsg": 4326,
        "axis_order": "longitude, latitude",
        "bbox_lonlat": [round(float(value), 9) for value in bbox],
        "vertex_count": len(points),
        "relative_roundtrip_max_error_metres": float(error.max()),
        "invalid_after_transform": int((~shapely.is_valid(geographic)).sum()),
    }


def inspect_layer(scope, code_field):
    path, ids, geometries, crs, encoding = archive_boundaries(scope, code_field)
    valid = shapely.is_valid(geometries)
    empty = shapely.is_empty(geometries)
    eligible = valid & ~empty
    codes = np.asarray(ids, dtype=str)
    duplicates = {code: n for code, n in Counter(ids).items() if code and n > 1}
    normalized = shapely.to_wkb(shapely.normalize(geometries))
    result = {
        "path": path.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "epsg": crs.to_epsg(),
        "crs_name": crs.name,
        "native_bbox_xy_metres": [round(float(value), 6) for value in shapely.total_bounds(geometries)],
        "attribute_encoding": encoding,
        "code_field": code_field,
        "features": len(ids),
        "empty_geometries": int(empty.sum()),
        "missing_codes": ids.count(""),
        "duplicate_codes": duplicates,
        "normalized_wkb_duplicate_excess": len(normalized) - len(set(normalized)),
        "geometry_types": dict(sorted(Counter(geom.geom_type for geom in geometries).items())),
        "invalid_geometries": {
            code: str(reason)
            for code, reason in zip(codes[~valid], shapely.is_valid_reason(geometries[~valid]), strict=True)
        },
        "eligible_for_overlay": int(eligible.sum()),
        "reprojection": reproject(geometries, crs),
    }
    if eligible.any():
        result["within_layer"] = relationship_metrics(codes[eligible], geometries[eligible])
        coverage = shapely.union_all(geometries[eligible])
        result["feature_area_sum_m2"] = square_metres(shapely.area(geometries[eligible]).sum())
        result["union_area_m2"] = square_metres(coverage.area)
    else:
        coverage = shapely.GeometryCollection()
    return result, coverage


def compare_extent(child, parent):
    """Compare total valid geometry sets, keeping both difference directions."""
    return {
        "child_union_minus_parent_m2": square_metres(child.difference(parent).area),
        "parent_minus_child_union_m2": square_metres(parent.difference(child).area),
        "intersection_m2": square_metres(child.intersection(parent).area),
    }


def read_profile(name):
    return json.loads((OUTPUT.parent / name).read_text(encoding="utf-8"))


def official_code_evidence():
    """Use official code versions and their observed legacy geometry join results."""
    profile = read_profile("task-002-spatial-population.json")
    history = {}
    for archive_path in sorted(RAW.glob("jscode-*.zip")):
        version = archive_path.stem.removeprefix("jscode-")
        with ZipFile(archive_path) as archive:
            parts = {
                Path(name).name.partition(".")[0].lower(): archive.read(name).splitlines()[1:]
                for name in archive.namelist()
                if name and not name.endswith((".xlsx", "/"))
            }
        admins = {}
        for line in parts["kikcd_h"]:
            code = line[:8].decode("ascii")
            if code in AFFECTED_DONG_CODES:
                admins[code] = {
                    "admin_code_10": line[:10].decode("ascii"),
                    "name": line[73:104].decode("cp949").strip(),
                    "created": line[104:112].decode("ascii").strip(),
                    "legal_codes_10": [],
                }
        for line in parts["kikmix"]:
            code = line[:8].decode("ascii")
            if code in admins:
                admins[code]["legal_codes_10"].append(line[104:114].decode("ascii"))
        history[version] = dict(sorted(admins.items()))
    return {
        "official_history": history,
        "official_retired_history": retired_code_evidence(),
        "official_master_to_legacy_polygon": {
            version: {k: v for k, v in stats.items() if k != "name_mismatch"}
            for version, stats in profile["J07_master_geometry"].items()
        },
    }


def retired_code_evidence():
    """Read the active+retired supplement for predecessors omitted by active snapshots."""
    with ZipFile(RETIRED_CODES) as archive:
        member = next(name for name in archive.namelist()
                      if Path(name).name.startswith("KIKcd_H.") and not name.endswith(".xlsx"))
        main_rows = archive.read(member).splitlines()[1:]
        member = next(name for name in archive.namelist()
                      if Path(name).name.startswith("KIKmix.") and not name.endswith(".xlsx"))
        jurisdiction_rows = archive.read(member).splitlines()[1:]
    matched = {}
    for line in main_rows:
        code = line[:10].decode("ascii")
        if code in FORMER_DONG_CODES:
            matched[code] = {
                "name": line[73:104].decode("cp949").strip(),
                "created": line[104:112].decode("ascii").strip(),
                "retired": line[113:121].decode("ascii").strip(),
                "jurisdictions": [],
            }
    for line in jurisdiction_rows:
        code = line[:10].decode("ascii")
        if code in matched:
            matched[code]["jurisdictions"].append({
                "legal_code_10": line[104:114].decode("ascii"),
                "created": line[146:154].decode("ascii").strip(),
                "retired": line[155:163].decode("ascii").strip(),
            })
    return {
        "raw": RETIRED_CODES.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(RETIRED_CODES.read_bytes()).hexdigest(),
        "codes": matched,
    }


def commercial_dong_vintage():
    """Count quarter presence for legacy and current administrative codes."""
    observations = {}
    for family in ("estimated-sales", "stores"):
        series = {}
        for path in sorted(RAW.parent.glob(f"{family}-seoul-admin-dong-*.zip")):
            with ZipFile(path) as archive:
                member = next(name for name in archive.namelist()
                              if name.lower().endswith(".csv") and "__MACOSX/" not in name)
                with TextIOWrapper(archive.open(member), encoding="cp949", newline="") as stream:
                    counts = {code: set() for code in sorted(AFFECTED_DONG_CODES)}
                    for row in csv.DictReader(stream):
                        code = row["행정동_코드"]
                        if code in counts:
                            counts[code].add(row["기준_년분기_코드"])
            series[path.name] = {code: sorted(periods) for code, periods in counts.items()}
        sample = RAW / f"{family}-seoul-admin-dong-2026q2.xml"
        rows = ElementTree.parse(sample).findall(".//row")
        series[sample.name] = {
            "row_count": len(rows),
            "observed_codes": sorted({row.findtext("ADSTRD_CD") for row in rows}),
            "evidence_scope": "bounded API sample",
        }
        observations[family] = series
    return observations


def main():
    results = {}
    unions = {}
    for source, (scope, code_field) in SOURCES.items():
        results[source], unions[source] = inspect_layer(scope, code_field)
        print(source, results[source]["features"], len(results[source]["invalid_geometries"]), flush=True)
    extent = {
        "gu_vs_seoul": compare_extent(unions["S-GU"], unions["S-SEOUL"]),
        "dong_vs_seoul": compare_extent(unions["S-DONG"], unions["S-SEOUL"]),
        "dong_vs_gu": compare_extent(unions["S-DONG"], unions["S-GU"]),
        "area_vs_seoul": compare_extent(unions["S-AREA"], unions["S-SEOUL"]),
    }
    commercial_joins = {
        name: stats for name, stats in read_profile("task-002-commercial.json")["joins"].items()
        if name.startswith(("J07_", "J08_"))
    }
    output = {
        "toolchain": {"shapely": shapely.__version__, "geos": shapely.geos_version_string, "pyshp": shapefile.__version__,
                      "pyproj": pyproj.__version__, "proj": pyproj.proj_version_str},
        "positive_area_epsilon_m2": EPSILON_M2,
        "native_geometry_edited": False,
        "overlays_use_valid_nonempty_source_features_only": True,
        "layers": results,
        "coverage": extent,
        "codes": official_code_evidence() | {
            "commercial_stat_to_legacy_polygon": commercial_joins,
            "commercial_dong_vintage": commercial_dong_vintage(),
        },
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
