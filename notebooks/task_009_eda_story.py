"""Conclusion-first, offline EDA from public Seoul commercial aggregates only."""

from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path

from task_009_eda_five_render import render as full_five

CSS = """
:root{font:16px system-ui,'Malgun Gothic',sans-serif;color:#17352e;background:#f2f7f4}
body{margin:0}main{max-width:1050px;margin:auto;padding:24px}header,section{border-radius:16px;
padding:22px 24px;margin-bottom:16px}header{background:#143d32;color:white}
section{background:white;border:1px solid #cdded5}h1,h2{margin:0 0 .55em}p{line-height:1.6}
img,svg{width:100%;height:auto}table{border-collapse:collapse;text-align:left;width:100%}
td,th{border-bottom:1px solid #cdded5;padding:.45em}summary{cursor:pointer}
details iframe{display:block;border:0;width:100%;height:780px;margin-top:12px}
@media(max-width:600px){main{padding:12px}header,section{padding:15px}}
"""
PERIODS = ("2021–23", "2024")
SOURCE_LINKS = (
    '<a href="https://data.seoul.go.kr/dataList/OA-22175/S/1/datasetView.do">행정동 추정매출(OA-22175)</a> · '
    '<a href="https://data.seoul.go.kr/dataList/OA-22172/S/1/datasetView.do">행정동 점포(OA-22172)</a>'
)
CAP = 3.0


def missing_matrix(report):
    if report["holdout_opened"] or report["model_run"]:
        raise ValueError("expected observation-only development data")
    if set(report["periods"]) != set(PERIODS):
        raise ValueError("unexpected EDA reporting periods")
    for code, label in report["industries"].items():
        row = []
        for measure in ("sales", "stores"):
            for span in PERIODS:
                info = report["periods"][span]
                n = info["union"]
                count = info["industry"][code][measure]["observed"]
                rate = 100 * (n - count) / n
                if not 0 <= rate <= CAP:
                    raise ValueError("coverage exceeds fixed chart bounds")
                row.append(rate)
        yield code, label, row


def missing_chart(report):
    rows = list(missing_matrix(report))
    title = "다섯 업종의 미관측률 (%)"
    desc = "추정매출과 점포를 같은 0~3% 척도로 비교. 2021~23과 2024는 별도 기간입니다."
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 830 320" role="img" '
        'aria-labelledby="title desc">',
        f'<title id="title">{title}</title><desc id="desc">{desc}</desc>',
        '<rect width="830" height="320" rx="16" fill="#f4f8f5"/>',
        '<g font-family="Malgun Gothic,Apple SD Gothic Neo,Noto Sans CJK KR,sans-serif" '
        'font-size="15" fill="#17352e">',
        f'<text x="18" y="32" font-size="23" font-weight="700">{title}</text>',
        '<text x="18" y="56">모든 막대 공통: 0~3% · 0.00%는 미관측 없음</text>',
    ]
    for x, label in zip(
        (128, 304, 480, 656),
        ("매출 2021~23", "매출 2024", "점포 2021~23", "점포 2024"),
        strict=True,
    ):
        parts.append(f'<text x="{x}" y="95" font-weight="700">{label}</text>')
    for i, (_, label, rates) in enumerate(rows):
        y = 119 + 33 * i
        parts.append(f'<text x="18" y="{y + 16}">{escape(label)}</text>')
        for j, (rate, x) in enumerate(zip(rates, (128, 304, 480, 656), strict=True)):
            color = "#347d63" if j % 2 == 0 else "#70578d"
            parts.extend(
                [
                    f'<rect x="{x}" y="{y + 4}" width="100" height="8" rx="4" fill="#dce8e2"/>',
                    f'<rect x="{x}" y="{y + 4}" width="{100 * rate / CAP:.4f}" '
                    f'height="8" rx="4" fill="{color}"/>',
                    f'<text x="{x + 108}" y="{y + 12}" font-size="13">{rate:.2f}%</text>',
                ]
            )
    parts.extend(
        [
            '<text x="18" y="302" font-size="13">자료: 서울신용보증재단 · 서울 열린데이터광장 '
            "OA-22175·OA-22172, 2021~24 Loconomy 가공 집계</text>",
            "</g></svg>",
        ]
    )
    return "\n".join(parts) + "\n"


def render(report):
    pre, post = (report["periods"][period] for period in PERIODS)
    sales_shares = "".join(
        f"<tr><th scope='row'>{escape(name)}</th>"
        + "".join(
            f"<td>{span['industry'][code]['sales']['common_share_of_observed_value']:.1%}</td>"
            for span in (pre, post)
        )
        + "</tr>"
        for code, name in report["industries"].items()
    )
    totals = " / ".join(
        f"{span['common']:,}/{span['union']:,} ({span['common_share']:.1%})" for span in (pre, post)
    )
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport"
content="width=device-width,initial-scale=1"><title>Loconomy · 서울 상권 데이터 탐색</title>
<style>{CSS}</style><main><header><p>LOCONOMY / 데이터 탐색</p>
<h1>다섯 업종은 비교할 수 있다.<br>다만 매출이 빠지는 비중은 다르다.</h1>
<p>서울 2021~24 · 2024 집계기준 변경 별도 · 2025 최종 검증 미사용</p></header>
<section><h2>01 빈칸은 어디에 있나?</h2><p>분식은 매출 미관측률이 두 기간 모두 가장 높습니다.
슈퍼마켓 점포는 두 기간 모두 미관측 0.00%입니다.</p>{missing_chart(report)}
<p>분모는 두 원천과 다섯 업종에 등장한 같은 분기의 동 코드 합집합(분기당 425개)입니다.
공식 동 명부가 아닙니다. 미관측은 실제 0이 아닙니다(관측된 0: 매출 0건, 점포 1건).</p></section>
<section><h2>02 비교 표본을 맞추면 무엇이 빠지나?</h2>
<p>매출과 점포가 다 있는 공통 동×분기는 <b>{totals}</b>입니다.
약 96%가 남아도 슈퍼마켓의 관측 매출액은 약 3%가 빠집니다.</p>
<table><thead><tr><th>공통표본에 남은 관측 매출액 비율</th><th>2021~23</th><th>2024</th></tr></thead>
<tbody>{sales_shares}</tbody></table>
<p>업종 규모는 전체 관측, 업종 간 비교는 공통표본을 나란히 봅니다.
분기마다 같은 동이 남지는 않습니다. 2024년 전후를 단일 성장률로 해석하지 않습니다.</p></section>
<section><h2>03 어디까지 말할 수 있나?</h2><p>상권 관측 범위에 관한 탐색 결과이며 예측 정확도나
서비스 대상 확대의 근거가 아닙니다. 주거·교차 관측 집계는 공개본에 넣지 않았습니다.</p>
<details><summary>추이·방법 부록 펼치기 (13개 차트)</summary><iframe title="상권 EDA 세부 차트"
loading="lazy" sandbox srcdoc="{escape(full_five(report), quote=True)}"></iframe></details></section>
<p>출처: 서울신용보증재단 제공, 서울 열린데이터광장 {SOURCE_LINKS}.
2021~24 자료를 Loconomy에서 가공한 서울 전체 업종·분기 집계입니다.</p></main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--svg", type=Path)
    args = parser.parse_args()
    source = Path("data/profiling/task-009-eda-five.json")
    report = json.loads(source.read_text(encoding="utf8"))
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        out.write(render(report))
    if args.svg:
        with args.svg.open("x", encoding="utf8", newline="\n") as out:
            out.write(missing_chart(report))


if __name__ == "__main__":
    main()
