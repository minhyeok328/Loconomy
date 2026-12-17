import json
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "notebooks"))

from task_009_eda_story import missing_chart, missing_matrix, render  # noqa: E402


def document():
    return json.loads((ROOT / "data/profiling/task-009-eda-five.json").read_text(encoding="utf8"))


def test_coverage_does_not_confuse_measured_zero_with_missing():
    r = document()
    rows = {code: values for code, _, values in missing_matrix(r)}
    assert rows["CS300001"][2:] == [0, 0]
    assert [round(x, 2) for x in rows["CS100008"][:2]] == [2.49, 2.76]
    xml = ElementTree.fromstring(missing_chart(r))
    bars = [node.attrib["width"] for node in xml.iter("{http://www.w3.org/2000/svg}rect")]
    assert bars.count("0.0000") >= 2


def test_public_report_has_conclusions_and_commercial_only_appendix():
    html = render(document())
    assert "95.8%" in html and "95.9%" in html and "약 3%" in html
    assert html.count("&lt;svg") == 13
    assert "raw_address" not in html and "source_record_key" not in html
    assert "OA-22175" in html and "OA-22172" in html


def test_refuses_an_open_holdout():
    r = document()
    r["holdout_opened"] = True
    with pytest.raises(ValueError):
        render(r)
