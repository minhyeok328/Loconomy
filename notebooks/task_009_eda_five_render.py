"""Offline SVG report, no external assets or script."""

from math import ceil

from task_009_eda_render import CSS, PALETTE, fig, fmt, linechart, table

PALETTE.update({"슈퍼마켓": "#087891", "분식": "#942557", "공통표본": "#183c3a"})
CSS_EXTRA = """
.metric-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
.metric-grid figure{border:1px solid var(--line);border-radius:12px;padding:12px;margin:0}
.recap{font-size:15px;margin:10px 0}
@media(max-width:720px){.metric-grid{grid-template-columns:1fr}}
"""


def pct(a):
    return "자료 없음" if a is None else fmt(100 * a, 1) + "%"


def ratio(x, y):
    return 100 * x / y if x is not None and y else None


def axis_limit(series):
    peak = max((v for values in series.values() for v in values if v is not None), default=0.0)
    step = 0.1 if peak <= 1 else 0.5
    return max(step * 2, round(ceil(peak * 1.10 / step) * step, 2))


def render(report):
    rows = report["quarters"]
    periods = report["periods"]
    codes = report["industries"]
    labels = [q["quarter"] for q in rows]
    first, second = (periods[x] for x in ("2021–23", "2024"))
    cover_by_metric = {}
    for m, title in (("sales", "명목 추정매출"), ("stores", "원천 점포 수")):
        all_series = {
            n: [ratio(q["industries"][k][m]["missing"], q["denominator"]) for q in rows]
            for k, n in codes.items()
        }
        ymax = axis_limit(all_series)
        cover_by_metric[m] = fig(
            f"{title} 미관측률 · 0~{fmt(ymax, 2).rstrip('0').rstrip('.')}%",
            linechart(title + " 미관측률", all_series, labels, ymax=ymax, ymin=0, cut=12, ydec=2),
            "미관측률 = 100% − 관측률. 두 그래프 모두 0에서 시작하지만 세로축 범위가 다릅니다.",
        )
    common_coverage = [ratio(q["common"], q["denominator"]) for q in rows]
    chart = fig(
        "5업종의 매출과 점포가 모두 있는 공통 동 · %",
        linechart(
            "공통 동 비율", {"공통표본": common_coverage}, labels, ymin=0, ymax=100, cut=12, ydec=0
        ),
        "공통표본은 두 지표×다섯 업종, 즉 10개 값이 같은 동·분기에 모두 있을 때 포함. 실제 0은 포함합니다. 세로축은 0~100%입니다.",
    )
    chart_grid = ""
    for k, n in codes.items():
        for field, unit, scale, title in (
            ("sales", "조 원", 1e12, "명목 추정매출"),
            ("stores", "천 개", 1e3, "원천 점포 수"),
        ):
            s = {
                n: [
                    q["industries"][k][field]["total_all"] / scale
                    if q["industries"][k][field]["total_all"] is not None
                    else None
                    for q in rows
                ],
                "공통표본": [
                    q["industries"][k][field]["total_common"] / scale
                    if q["industries"][k][field]["total_common"] is not None
                    else None
                    for q in rows
                ],
            }
            chart_grid += fig(
                f"{n} · {title}({unit})",
                linechart(n + " " + title, s, labels, ymin=0, cut=12, ydec=1, dashed=("공통표본",)),
                f"{n}색=관측 전체 합 / 녹색 점선=공통표본 합. 2024 경계에서 선을 잇지 않습니다.",
            )
    phase_rows = []
    missing_sales = missing_stores = zero_sales = zero_stores = null_sales = null_stores = 0
    for p, x in periods.items():
        for k, n in codes.items():
            s = x["industry"][k]["sales"]
            t = x["industry"][k]["stores"]
            phase_rows.append(
                [
                    f"{p} · {n}",
                    f"{s['observed']:,} / {t['observed']:,}",
                    f"{pct(s['coverage'])} / {pct(t['coverage'])}",
                    f"{pct(s['common_share_of_observed_value'])} / {pct(t['common_share_of_observed_value'])}",
                ]
            )
            missing_sales += x["union"] - s["observed"]
            missing_stores += x["union"] - t["observed"]
            zero_sales += s["zero"]
            zero_stores += t["zero"]
            null_sales += s["explicit_null"]
            null_stores += t["explicit_null"]
    candidates = list(codes)[-2:]
    recap = " · ".join(
        f"{codes[k]}: 2021~23 매출 {pct(1 - first['industry'][k]['sales']['coverage'])}, "
        f"점포 {pct(1 - first['industry'][k]['stores']['coverage'])} / "
        f"2024 매출 {pct(1 - second['industry'][k]['sales']['coverage'])}, "
        f"점포 {pct(1 - second['industry'][k]['stores']['coverage'])}"
        for k in candidates
    )
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport"
    content="width=device-width,initial-scale=1"><title>Loconomy · 서울 상권 5업종 EDA</title>
    <style>{CSS}{CSS_EXTRA}</style><main>
    <header><div class="eyebrow">LOCONOMY · FIVE INDUSTRIES EDA</div>
    <h1>서울 상권 5업종,<br>같은 동에서 비교하기</h1>
    <p>한식·미용실·커피·음료에 슈퍼마켓과 분식을 더했습니다.
    2021~24년 행정동 추정매출과 점포 수를 ‘관측된 전체’와 ‘같은 동에서 모두 관측된 표본’으로 나눠 봤습니다.</p></header>
    <div class="stats"><div class="stat"><b>5개 업종</b><span>기존 3업종 + 탐색 후보 2개</span></div>
    <div class="stat"><b>{pct(first["common_share"])}</b><span>2021~23 공통 동×분기</span></div>
    <div class="stat"><b>{pct(second["common_share"])}</b><span>2024 공통 동×분기</span></div></div>
    <nav><ul><li><a href="#coverage">업종별 미관측률</a></li><li><a href="#common">공통표본</a></li>
    <li><a href="#trends">매출·점포 추이</a></li></ul></nav>
    <section id="coverage"><h2>01. 어느 업종에서 자료가 비었나</h2><p class="recap"><b>추가 업종 미관측률:</b> {recap}</p>
    <p>분모는 각 분기 5업종 매출·점포에 나타난 동 코드 합집합으로 이전과 같습니다.
    좌우 차트의 세로축 범위가 다르니 선의 높이가 아니라 % 값을 비교하세요.</p>
    <div class="dual">{cover_by_metric["sales"]}{cover_by_metric["stores"]}</div>
    <p>매출 미관측 {missing_sales:,}개(원천 값 비어 있음 {null_sales:,}개 포함), 관측 0은 {zero_sales:,}개.
    점포 미관측 {missing_stores:,}개(원천 값 비어 있음 {null_stores:,}개 포함), 관측 0은 {zero_stores:,}개.
    미관측을 0으로 바꾸지 않았습니다.</p></section>
    <section id="common"><h2>02. 같은 동에서 비교하면 얼마나 남나</h2>
    <p>2021~23년 합집합 {first["union"]:,} 동×분기 중 {first["common"]:,}개,
    2024년 {second["union"]:,}개 중 {second["common"]:,}개가 공통표본입니다.
    이 분모는 공식 행정동 명부가 아닌 해당 분기에 5업종 매출·점포 어느 쪽에든 코드가 나타난 합집합입니다.</p>
    {chart}<p>공통표본은 관측이 풍부한 동으로 치우칠 수 있고 매 분기 같은 동이 남는다는 뜻도 아닙니다.
    오른쪽 두 비율은 공통표본에 남은 업종별 관측 매출액/점포 수 합의 비중이며,
    공통 동×분기 비율과 다른 지표입니다.</p>
    {table(["기간 · 업종", "관측키 매출/점포", "관측률 매출/점포", "관측값 합 중 공통표본 매출/점포"], phase_rows)}
    </section>
    <section id="trends"><h2>03. 관측 전체와 공통표본 추이</h2>
    <div class="note">공급처가 2024년부터 상업 공간 집계 기준을 바꿨습니다. 2023→2024를 동일 기준 성장률로 해석하지 않습니다.</div>
    <div class="metric-grid">{chart_grid}</div>
    <p>명목 추정매출은 물가 조정 전입니다. 점포는 분기별 원천 추계의 합으로, 기간 내 중복 제거한 고유 점포 수도 폐업 건수도 아닙니다.
    업종과 지표별 축이 달라 그래프 높이로 업종의 규모를 비교하면 안 됩니다.</p></section>
    <section><h2>이번에 바뀌지 않은 것</h2><p>이 표는 5개 업종의 자료를 비교하기 위한 EDA입니다.
    모델·라벨·서비스 범위를 바꾸지 않았고, 2025년 검증용 자료는 읽지 않았습니다.
    당시 경계와 공개시점을 입증한 Track B 결과가 아닙니다.</p></section>
    <footer>서울 열린데이터광장 행정동 추정매출 OA-22175 · 행정동 점포 OA-22172.
    2021~24 두 원천 {report["verified_sources"]}개 파일 원본 해시 대조. 개별 거래·주소·동 식별값은 포함하지 않았습니다.
    </footer></main></html>"""
