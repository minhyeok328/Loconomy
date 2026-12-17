"""Inline SVG and aggregate tables: a self-contained, no-script Korean EDA brief."""

from html import escape
from math import ceil, floor
from statistics import median

PALETTE = {
    "주거": "#126053",
    "한식": "#6650a5",
    "미용실": "#b24b1b",
    "커피·음료": "#3563b1",
    "거래수": "#3265af",
    "2021~23": "#126053",
    "2024": "#995522",
    "상관": "#3563b1",
}
NAMES = {"food": "한식", "hair": "미용실", "coffee": "커피·음료"}
CSS = """
:root{color-scheme:light;--ink:#183334;--muted:#435e5b;--line:#d5e0dc;--accent:#16594d;
background:#f3f8f5;color:var(--ink);font-family:'Pretendard','Malgun Gothic','Apple SD Gothic Neo',sans-serif}
body{margin:0}main{max-width:1050px;margin:auto;padding:40px 22px 60px}header{padding:48px 44px;
background:linear-gradient(120deg,#16423a,#216455);color:#fff;border-radius:22px}h1{font-size:clamp(32px,6vw,57px);
line-height:1.15;margin:.25em 0 .45em;letter-spacing:-.06em}h2{font-size:25px;letter-spacing:-.04em;margin:0 0 10px}
h3{margin:4px 0;color:var(--accent);font-size:16px}p,li{line-height:1.65}p{margin:.5em 0 1em}
header p{max-width:760px;margin-bottom:0;color:#e5f4ea}.eyebrow{font-weight:700;color:#c7e7d6;letter-spacing:.075em;font-size:13px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;margin:20px 0 24px}.stat,section{background:#fff;
border:1px solid var(--line);border-radius:17px;padding:22px}.stat b{display:block;font-size:clamp(20px,3vw,32px);color:var(--accent)}
.stat span,small,figcaption,details{font-size:13px;color:var(--muted)}section{margin-top:19px;padding:24px}
figure{margin:12px 0}figcaption{padding:4px 0}.dual{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.chart{width:100%;height:auto;display:block}svg text{font-size:13px;fill:#35534f;white-space:pre}svg .grid{stroke:#dce7e1}
svg .cut{stroke:#9a5b32;stroke-dasharray:5 4;opacity:.85}svg .zero{stroke:#56746b;stroke-width:1.5}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:7px 0 0;font-size:13px}.swatch{display:inline-block;
width:11px;height:11px;border-radius:50%;margin-right:5px}table{border-collapse:collapse;width:100%;font-size:13px;
font-variant-numeric:tabular-nums}td,th{text-align:right;border-bottom:1px solid var(--line);padding:7px 8px}
td:first-child,th:first-child{text-align:left}th{color:var(--muted)}.tabwrap{overflow:auto}summary{cursor:pointer;font-weight:700}
.note{background:#fff7e6;border-left:4px solid #bd7b37;padding:9px 13px;border-radius:7px;font-size:14px}
nav ul{display:flex;padding:0;gap:10px 18px;flex-wrap:wrap;list-style:none;margin:8px 0}a{color:var(--accent)}
footer{margin-top:20px;font-size:13px;color:var(--muted)}.tag{font-size:11px;font-weight:bold;background:#e6f4ed;color:#175847;
border-radius:999px;padding:5px 8px;white-space:nowrap}.inline{margin-right:10px}
@media(max-width:670px){main{padding:18px 11px 35px}header,section{padding:19px}.dual{grid-template-columns:1fr}
.stats{gap:5px}.stat{padding:10px}.stat span{font-size:11px}svg text{font-size:15px}}
@media print{body,:root{background:white}section,figure{break-inside:avoid}.stats{margin:12px 0}header{color:#163e36;
background:white;border:1px solid #c6ded1}header p,.eyebrow{color:#315a54}main{padding:0}}
"""


def fmt(x, decimals=0):
    return "자료 없음" if x is None else f"{x:,.{decimals}f}"


def legend(names):
    return (
        '<div class="legend">'
        + "".join(
            f'<span><i class="swatch" style="background:{PALETTE[k]}"></i>{k}</span>' for k in names
        )
        + "</div>"
    )


def linechart(title, series, labels, *, ymax=None, ymin=None, cut=None, ydec=0, dashed=()):
    width, height = 700, 286
    lx, rx, top, bot = 52, 680, 18, 231
    values = [v for s in series.values() for v in s if v is not None]
    lo = ymin if ymin is not None else floor(min(values, default=0) * 0.95)
    hi = ymax if ymax is not None else ceil(max(values, default=1) * 1.06)
    hi = hi if hi > lo else lo + 1

    def x(i):
        return lx + (rx - lx) * i / max(len(labels) - 1, 1)

    def y(v):
        return bot - (v - lo) / (hi - lo) * (bot - top)

    lines = [
        f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
    ]
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        lines.append(
            f'<line class="grid" x1="{lx}" x2="{rx}" y1="{y(v):.2f}" y2="{y(v):.2f}"/>'
            f'<text x="{lx - 8}" y="{y(v) + 4:.2f}" text-anchor="end">{fmt(v, ydec)}</text>'
        )
    for i, tick in enumerate(labels):
        if i % 4 == 0 or i == len(labels) - 1:
            lines.append(
                f'<text x="{x(i):.2f}" y="{bot + 25}" text-anchor="middle">{escape(tick)}</text>'
            )
    if cut is not None:
        mid = (x(cut - 1) + x(cut)) / 2
        lines.append(f'<line class="cut" x1="{mid}" x2="{mid}" y1="{top}" y2="{bot}"/>')
        lines.append(f'<text x="{mid + 6}" y="{bot - 10}">2024 정의 변경</text>')
    for name, vals in series.items():
        color = PALETTE[name]
        stroke = ' stroke-dasharray="5 4"' if name in dashed else ""
        prev = None
        for i, v in enumerate(vals):
            if v is None:
                prev = None
                continue
            xx, yy = x(i), y(v)
            if prev is not None and i != cut:
                lines.append(
                    f'<line x1="{prev[0]:.2f}" y1="{prev[1]:.2f}" x2="{xx:.2f}" y2="{yy:.2f}" '
                    f'stroke="{color}" stroke-width="2.8"{stroke}/>'
                )
            lines.append(
                f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="3.4" fill="{color}">'
                f"<title>{escape(labels[i])} {name}: {fmt(v, 2)}</title></circle>"
            )
            prev = (xx, yy)
    return "".join(lines) + "</svg>" + legend(series)


def bar(title, labels, series, limit, *, signed=False):
    left, right, top = 128, 672, 25
    group = 58
    height = top + group * len(labels) + 61
    lo = -limit if signed else 0

    def x(v):
        return left + (right - left) * (v - lo) / (limit - lo)

    rendered = [
        f'<svg class="chart" viewBox="0 0 700 {height}" role="img" aria-label="{escape(title)}">'
    ]
    for i in range(5):
        v = lo + (limit - lo) * i / 4
        rendered.append(
            f'<line class="{"zero" if v == 0 else "grid"}" x1="{x(v):.2f}" x2="{x(v):.2f}" '
            f'y1="{top}" y2="{height - 39}"/><text x="{x(v):.2f}" y="{height - 14}" '
            f'text-anchor="middle">{v:.2g}</text>'
        )
    for idx, k in enumerate(labels):
        y = top + idx * group + 20
        rendered.append(f'<text x="{left - 11}" y="{y + 4}" text-anchor="end">{escape(k)}</text>')
        for j, (name, vals) in enumerate(series.items()):
            v, n = vals[idx]
            if v is None:
                continue
            ybar = y - 10 + j * 20
            x_left, w = min(x(v), x(0)), abs(x(v) - x(0))
            rendered.append(
                f'<rect x="{x_left:.2f}" y="{ybar}" width="{max(w, 1):.2f}" height="14" rx="3" '
                f'fill="{PALETTE[name]}"><title>{k} {name}: {v:.3f} / n={n:,}</title></rect>'
            )
    return "".join(rendered) + "</svg>" + (legend(series) if len(series) > 1 else "")


def table(headers, rows):
    start = '<div class="tabwrap"><table><thead><tr>' + "".join(
        f'<th scope="col">{x}</th>' for x in headers
    )
    start += "</tr></thead><tbody>"
    return (
        start
        + "".join(
            "<tr>"
            + f'<th scope="row">{r[0]}</th>'
            + "".join(f"<td>{x}</td>" for x in r[1:])
            + "</tr>"
            for r in rows
        )
        + "</tbody></table></div>"
    )


def fig(title, svg, caption):
    return f"<figure><h3>{title}</h3>{svg}<figcaption>{caption}</figcaption></figure>"


def render(r):
    t = r["timeline"]
    c = r["coverage"]
    vol = r["volume"]
    lag = r["lag"]
    labels = [x["period"] for x in t]
    counts = r["mapping_counts"]

    def source_rate(key):
        return [100 * x["series"][key]["observed"] / x["denominator"] for x in c]

    coverage_rows = [
        [
            x["period"],
            fmt(x["denominator"]),
            fmt(x["series"]["housing"]["observed"]),
            fmt(x["series"]["housing10"]["observed"]),
            *[f"{x['series'][k]['observed']:,} / {x['series'][k]['missing']:,}" for k in NAMES],
        ]
        for x in c
    ]
    med_rates = {k: median(source_rate(k)) for k in NAMES}
    observed_zeros = sum(x["series"][k]["zero"] for x in c for k in NAMES)
    source_nulls = sum(x["series"][k]["source_null"] for x in c for k in NAMES)
    missing_keys = sum(x["series"][k]["missing"] for x in c for k in NAMES)
    low = next(v for v in vol[0]["rows"] if v["tier"] == "1–9")
    mid = next(v for v in vol[0]["rows"] if v["tier"] == "20–49")
    lag_max = max((abs(x["r"]) for x in lag["lags"] if x["r"] is not None), default=None)
    lag_message = (
        f"이 표본에서는 세 시차 모두 |r| {lag_max:.3f} 이하였습니다."
        if lag_max is not None
        else "공통 표본 또는 변동이 부족해 상관을 계산하지 않았습니다."
    )
    cov = fig(
        "분기별 관측률 · %",
        linechart(
            "분기별 주거·세 업종의 관측률",
            {"주거": source_rate("housing10"), **{v: source_rate(k) for k, v in NAMES.items()}},
            labels,
            ymin=0,
            ymax=100,
            cut=12,
        ),
        "분모=같은 분기 주거·세 업종 중 하나라도 나타난 동 코드의 합집합. "
        "주거 선은 10건 이상 거래 동. 합집합은 서울 행정동 전체 명부가 아니며 엇갈린 역사 코드는 따로 셉니다.",
    )
    price = fig(
        "서울 아파트 거래 · 만 원/㎡",
        linechart(
            "서울 아파트 거래별 면적당 가격 중앙값",
            {"주거": [x["median_krw_per_sqm"] / 10000 for x in t]},
            labels,
        ),
        "서울 유효 거래의 건별 원/㎡ 중앙값. 지역별 중앙값을 다시 평균하지 않았습니다.",
    )
    trades = fig(
        "아파트 매매 · 건",
        linechart(
            "서울 분기별 아파트 매매 거래수",
            {"거래수": [x["active_trades"] for x in t]},
            labels,
            ymin=0,
        ),
        "명시적 취소는 제외. 주소가 한 동으로 연결되지 않은 거래도 서울 전체 집계에는 포함합니다.",
    )
    sm = fig(
        "행정동에서 관측된 명목 추정매출 합 · 조 원",
        linechart(
            "세 업종의 관측 추정매출 합",
            {
                name: [
                    None
                    if x["sales"][k]["total_krw"] is None
                    else x["sales"][k]["total_krw"] / 1e12
                    for x in t
                ]
                for k, name in NAMES.items()
            },
            labels,
            ymin=0,
            cut=12,
            ydec=1,
        ),
        "업종별 해당 분기에 값이 있는 동만 합산. 2024 선 단절은 원천 공간 기준 변화 표시입니다. "
        "실질 매출이나 전수 총액으로 보지 않습니다.",
    )
    volrows = [(x["period"], a) for x in vol for a in x["rows"]]
    vnames = ["1–9", "10–19", "20–49", "50+"]
    volvals = {
        x["period"]: [
            (a["median_abs_pct"], a["n"]) for k in vnames for a in x["rows"] if a["tier"] == k
        ]
        for x in vol
    }
    max_abs = max((a for vs in volvals.values() for a, _ in vs if a is not None), default=1)
    vfig = fig(
        "직전 분기 거래량 구간별 전분기 대비 절대 변동률 중앙값 · %",
        bar("거래량 구간별 가격 절대 변동 지표", vnames, volvals, max(1, ceil(max_abs * 1.15))),
        "현재가 아닌 직전 분기 거래 건수로 구분. 각 동에서 연속 두 분기의 원/㎡ 중앙값을 비교합니다. "
        "1~9건 구간은 모형 투입 대상이 아닌 불안정성을 보여주는 참고군입니다.",
    )
    lvalues = [(x["r"], x["n"]) for x in lag["lags"]]
    lfig = fig(
        "커피 명목매출 변화와 아파트 가격 변화 · 피어슨 r (-1~+1)",
        bar(
            "과거 동일 표본 주거와 커피 변화의 시차 상관",
            ["커피가 1분기 앞", "같은 분기", "커피가 1분기 뒤"],
            {"상관": lvalues},
            1,
            signed=True,
        ),
        f"2021~23 기간의 같은 동×기준분기 {lag['n']:,}개를 모든 시차에 공통 사용. 해당 두 주거 분기 모두 "
        "거래 10건 이상. 필요한 매출이 없는 행은 제외했고 0으로 채우지 않았습니다.",
    )
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport"
    content="width=device-width,initial-scale=1"><title>Loconomy · 서울 데이터 탐색</title><style>{
        CSS
    }</style>
    <main><header><div class="eyebrow">LOCONOMY · EXPLORATORY DATA ANALYSIS</div>
    <h1>서울의 집값과 상권,<br>무엇이 실제로 관측됐나</h1>
    <p>서울 아파트 실거래와 한식·미용실·커피·음료의 행정동 추정매출을 2021년 1분기부터 2024년 4분기까지 살펴봤습니다.
    예측 점수보다 먼저 자료가 겹치는 구간과 흔들리는 지표를 확인했습니다.</p></header>
    <div class="stats"><div class="stat"><b>{
        counts["active"]:,}</b><span>서울 유효 아파트 거래</span></div>
    <div class="stat"><b>{
        counts["mapped"] / counts["active"]:.1%}</b><span>현재 주소 기준 단일 동 매칭</span></div>
    <div class="stat"><b>16개 분기</b><span>2021–24 관측 · 2025 미개봉</span></div></div>
    <nav><ul><li><a href="#coverage">관측률</a></li><li><a href="#timeline">분기 흐름</a></li>
    <li><a href="#volume">거래량·변동폭</a></li><li><a href="#lag">동행과 시차</a></li></ul></nav>
    <section id="coverage"><h2>01. 어느 분기에 자료가 겹쳤나</h2>
    <p>분기 관측률 중앙값: {
        ", ".join(f"{NAMES[k]} {v:.1f}%" for k, v in med_rates.items())
    }. 미관측은 매출이 0이었다는 뜻이 아닙니다. 주거에서 거래 10건 이상 동의 관측률 중앙값은 {
        median(source_rate("housing10")):.1f}%입니다.</p>{cov}
    <p>세 업종의 동×업종×분기에서 미관측 {missing_keys:,}개(원천 행은 있지만 값이 빈 경우 {
        source_nulls:,}개 포함),
    관측값이 실제 0인 경우 {observed_zeros:,}개. 둘을 같은 값으로 처리하지 않았습니다.</p>
    <details><summary>분기별 분모와 관측 / 미관측 건수</summary>{
        table(
            ["분기", "합집합", "주거 1건+", "주거 10건+", "한식", "미용실", "커피·음료"],
            coverage_rows,
        )
    }</details></section>
    <section id="timeline"><h2>02. 거래수·가격과 상권 매출은 다른 눈금으로</h2>
    <div class="dual">{price}{trades}</div>{sm}
    <div class="note">서울시 자료는 2024년부터 상업 공간 집계 기준이 달라졌습니다. 2023→2024 변화를 같은 기준의 성장률로 계산하지 않습니다.</div></section>
    <section id="volume"><h2>03. 거래가 적은 동의 가격은 더 흔들리나</h2>
    <p>2021~23년 표본에서 직전 거래 1~9건인 동의 가격 이동 폭 중앙값은 {
        fmt(low["median_abs_pct"], 1)
    }%,
    20~49건인 동은 {
        fmt(mid["median_abs_pct"], 1)
    }%였습니다. 거래 수를 함께 표시해야 하는 이유입니다.</p>{vfig}
    <details><summary>구간별 비교 표본과 변동폭</summary>{
        table(
            ["기간", "직전 거래수", "동×분기", "표본 비중", "중앙값 %", "75분위 %"],
            [
                [
                    group,
                    a["tier"],
                    fmt(a["n"]),
                    fmt(100 * a["share"], 1) if a["share"] is not None else "자료 없음",
                    fmt(a["median_abs_pct"], 2),
                    fmt(a["p75_abs_pct"], 2),
                ]
                for group, a in volrows
            ],
        )
    }</details>
    <p>이 변동폭은 실제 시장 가격 변화와 거래 대상의 구성 변화가 섞인 값입니다. 예측 오차나 원인으로 해석하지 않습니다.</p></section>
    <section id="lag"><h2>04. 집값과 커피 매출의 움직임이 앞뒤로 겹치나</h2><p>{lag_message}</p>{
        lfig
    }
    {
        table(
            ["커피 시차", "공통 동×분기 n", "상관 r"],
            [[f"{a['lag']:+d}분기", fmt(a["n"]), fmt(a["r"], 3)] for a in lag["lags"]],
        )
    }
    <p>상관은 인과도 예측 성능도 아닙니다. 최신 파일의 사후 정정, 계절성, 반복 관측된 동의 의존성을 아직 제거하지 않았습니다.</p></section>
    <section><h2>다음에 확인할 가설</h2><ol>
    <li>전년 동분기 변화율을 단순 기준선으로 두면 가격 변화 없음보다 나은가?</li>
    <li>예측 당시 확인할 수 있는 거래량으로 나눴을 때 어떤 구간에서 오차가 커지는가?</li>
    <li>반대 방향에서 주거 지표가 커피 매출의 변화율을 더 잘 설명하는가? 업종 쇠퇴 라벨과는 분리해 먼저 확인합니다.</li>
    </ol><h3>자료를 읽을 때</h3><p>확인한 원천 해시 {r["verified_files"]}개. 정형 관측 요약과
    2025년 12월 주소 기반의 잠정 매핑을 구분했습니다. 과거 주소·상권 경계가 입증된 것은 아닙니다.
    2025년 목표 기간, 학습, 모델 승인, 게시를 수행하지 않았습니다.</p></section>
    <footer>국토교통부 아파트 실거래 · 서울 열린데이터광장 행정동 추정매출 OA-22175 · 주소정보 원천 파일.
    원본·개별 거래·동 식별값을 포함하지 않은 집계 보고서입니다.</footer></main></html>"""
