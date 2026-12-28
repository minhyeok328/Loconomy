import { useRef } from "react";
import {
  places,
  district,
  labels,
  format,
  period,
  series,
  type Series,
} from "./seongsu";
import { Icon } from "./icon";

export function Chart({
  values,
  k,
  q,
  mini = false,
  large = false,
}: {
  values: number[];
  k: number;
  q: number;
  mini?: boolean;
  large?: boolean;
}) {
  const w = mini ? 64 : large ? 430 : 300,
    h = mini ? 28 : large ? 170 : 141,
    margin = mini ? 2 : 22;
  const min = Math.min(...values),
    max = Math.max(...values);
  const points = values.map((n, j) => [
    margin + (j * (w - 2 * margin)) / 7,
    h -
      margin -
      (mini ? 0 : 10) -
      ((n - min) / (max - min || 1)) * (h - (mini ? 5 : 60)),
  ]);
  const color = k < 2 ? "var(--home)" : "var(--shop)";
  return (
    <svg
      className={mini ? undefined : "chart"}
      width={mini ? 64 : undefined}
      height={mini ? 28 : undefined}
      viewBox={`0 0 ${w} ${h}`}
      aria-hidden="true"
    >
      {!mini &&
        [28, h / 2, h - 32].map((y) => (
          <path
            key={y}
            d={`M10 ${y} H${w - 10}`}
            stroke="var(--line)"
            strokeDasharray="3 5"
          />
        ))}
      <polyline
        key={values.join(",")}
        className="trace"
        stroke={color}
        strokeWidth={mini ? 1.8 : 2.7}
        strokeLinejoin="round"
        strokeLinecap="round"
        points={points.map((p) => p.join(",")).join(" ")}
        fill="none"
        pathLength="1"
      />
      {!mini &&
        points.map(([x, y], j) => (
          <g
            className="point"
            key={j}
            textAnchor="middle"
            style={{ animationDelay: j * 75 + 80 + "ms" }}
          >
            <circle cx={x} cy={y} r={j === 7 ? 4.5 : 3} fill={color} />
            <text
              x={x}
              y={y - 10}
              fontSize={large ? 13 : 12}
              fontWeight="600"
              fill="currentColor"
            >
              {values[j]}
            </text>
            <text
              x={x}
              y={h - 5}
              fontSize={large ? 12 : 11}
              fill="var(--muted)"
            >
              {period(q - 7 + j, true)}
            </text>
          </g>
        ))}
    </svg>
  );
}
export function MetricOptions({ business }: { business: boolean }) {
  return (business ? [2, 3] : [0, 1]).map((k) => (
    <option key={k} value={k}>
      {k === 0 ? "거래량" : labels[k]}
    </option>
  ));
}

type Props = {
  data: Series;
  id: number;
  q: number;
  metric: number;
  wide: boolean;
  axes: number[];
  mobile: boolean;
  height: number;
  min: number;
  max: number;
  resize: (height: number) => void;
  drag: (active: boolean) => void;
  setMetric: (k: number) => void;
  setAxis: (k: number) => void;
  expand: () => void;
  close: () => void;
  toggle: () => void;
  saved: boolean;
};
export default function AnalysisPanel({
  data,
  id,
  q,
  metric,
  wide,
  axes,
  mobile,
  height,
  min,
  max,
  resize,
  drag,
  setMetric,
  setAxis,
  expand,
  close,
  toggle,
  saved,
}: Props) {
  const start = useRef<number | null>(null);
  const values = series(data, id, metric, q);
  const delta = values[6] ? (values[7] / values[6] - 1) * 100 : null;
  const fields = wide ? axes : [metric];
  const caption = (k: number) => (k >= 2 ? "커피·음료 " : "") + labels[k];
  const buttons = (
    <>
      <button onClick={toggle} aria-pressed={saved}>
        {saved ? "✓ 담김" : "＋ 비교 담기"}
      </button>
      <button className={wide ? "back" : "primary"} onClick={expand}>
        {wide ? (
          "요약으로"
        ) : (
          <>
            <Icon name="expand" />
            상세 분석 확장
          </>
        )}
      </button>
    </>
  );
  return (
    <article
      className={"float " + (wide ? "wide" : "")}
      style={{ height }}
      aria-label="지역 상세"
    >
      <div className={wide ? "analysis" : "card"}>
        <div
          className="dragHead"
          title="위아래로 끌어 높이 조절"
          onPointerDown={(e) => {
            if (e.button !== 0 || (e.target as HTMLElement).closest("button"))
              return;
            e.currentTarget.setPointerCapture(e.pointerId);
            start.current = e.clientY + height;
            drag(true);
          }}
          onPointerMove={(e) => {
            if (
              start.current !== null &&
              e.currentTarget.hasPointerCapture(e.pointerId)
            )
              resize(start.current - e.clientY);
          }}
          onLostPointerCapture={() => {
            start.current = null;
            drag(false);
          }}
        >
          <div
            className="grip"
            tabIndex={0}
            role="separator"
            aria-label="상세 패널 높이 조절"
            aria-valuenow={Math.round(height)}
            aria-valuemin={min}
            aria-valuemax={max}
            onKeyDown={(e) => {
              const sizes: Record<string, number> = {
                ArrowUp: height + 48,
                ArrowDown: height - 48,
                Home: min,
                End: max,
              };
              if (Object.hasOwn(sizes, e.key)) {
                e.preventDefault();
                resize(sizes[e.key]);
              }
            }}
          />
          <div className={wide ? "bar" : "top between"}>
            <div>
              {!wide && <small>서울특별시 {district(id)}</small>}
              <h2>{places[id][0]}</h2>
            </div>
            {wide && (
              <>
                <small>최근 8분기</small>
                <span className="end" />
                {buttons}
              </>
            )}
            <button className="icon" aria-label="상세 닫기" onClick={close}>
              <Icon name="close" />
            </button>
          </div>
        </div>
        <div
          className="paneScroll"
          key={id + "-" + wide + "-" + q}
          tabIndex={0}
          role="region"
          aria-label="분기별 분석"
        >
          {!data.length ? (
            <p className="empty">공개할 수 있는 관측 자료가 아직 없습니다.</p>
          ) : (
            <>
              {wide ? (
                <div className="plots">
                  {axes.map((k, i) => (
                    <section className="plot" key={i}>
                      <div className="between">
                        <div className="row">
                          <span
                            style={{ color: i ? "var(--shop)" : "var(--home)" }}
                          >
                            {i ? "커피·음료" : "아파트"}
                          </span>
                          <select
                            aria-label={i ? "상권 분석 지표" : "주거 분석 지표"}
                            value={k}
                            onChange={(e) => setAxis(+e.target.value)}
                          >
                            <MetricOptions business={i === 1} />
                          </select>
                        </div>
                        <b>{format(data[id][k][7 + q], k)}</b>
                      </div>
                      <Chart
                        k={k}
                        q={q}
                        large={!mobile}
                        values={series(data, id, k, q)}
                      />
                    </section>
                  ))}
                </div>
              ) : (
                <>
                  <p className="kpi">{caption(metric)}</p>
                  <div className="hero between">
                    <strong>{format(values[7], metric)}</strong>
                    {delta !== null && (
                      <span
                        className="diff"
                        style={{ color: delta < 0 ? "#315ca7" : undefined }}
                      >
                        전 분기 대비 {delta > 0 ? "+" : ""}
                        {delta.toFixed(1)}%
                      </span>
                    )}
                  </div>
                  <Chart values={values} k={metric} q={q} />
                  <div className="facts">
                    {labels.map((_, k) =>
                      k === metric ? null : (
                        <button
                          key={k}
                          className={"between " + (k >= 2 ? "biz" : "")}
                          onClick={() => setMetric(k)}
                        >
                          <span>{caption(k)}</span>
                          <b>{format(data[id][k][7 + q], k)}</b>
                        </button>
                      ),
                    )}
                  </div>
                </>
              )}
              <section className="records">
                <h3>분기별 수치</h3>
                <table>
                  <thead>
                    <tr>
                      <th>기준 분기</th>
                      {fields.map((k) => (
                        <th key={k}>{caption(k)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from({ length: 8 }, (_, j) => (
                      <tr key={j}>
                        <td>{period(q - j)}</td>
                        {fields.map((k) => (
                          <td key={k}>{format(data[id][k][7 + q - j], k)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </>
          )}
        </div>
        {!wide && data.length > 0 && <div className="actions">{buttons}</div>}
      </div>
    </article>
  );
}
