import { metrics } from "../preview/model";

export const station = { longitude: 127.056102, latitude: 37.544569 };
// OpenFreeMap 주민센터 POI. 행정동 경계나 집계 기준점으로 사용하지 않습니다.
export const places = [
  ["성수2가3동", 127.055098, 37.548227],
  ["성수1가1동", 127.049643, 37.542068],
  ["성수1가2동", 127.044337, 37.546274],
  ["성수2가1동", 127.053961, 37.539503],
  ["송정동", 127.069529, 37.55461],
  ["화양동", 127.071396, 37.546483],
  ["자양4동", 127.066063, 37.534105],
  ["행당2동", 127.029349, 37.558229],
] as const;
export function district(id: number) {
  return id === 5 || id === 6 ? "광진구" : "성동구";
}
export const labels = [
  metrics.transaction_count.label,
  "㎡당 매매가 중앙값",
  metrics.estimated_sales_krw.label,
  metrics.store_count.label,
];
const units = ["건", "만원", "억", "개"];
export function format(n: number, k: number) {
  return n.toLocaleString("ko-KR") + units[k];
}
export function period(t: number, short = false) {
  const year = 2024 + Math.floor(t / 4),
    q = ((t + 8) % 4) + 1;
  return short ? `${year % 100}.${q}Q` : `${year}년 ${q}분기`;
}
export type Series = number[][][];
export function series(data: Series, id: number, k: number, q: number) {
  return data[id]?.[k]?.slice(q, q + 8) ?? [];
}
export function readView(p: URLSearchParams) {
  const index = (key: string, max: number, fallback: number) => {
    const text = p.get(key);
    return text !== null && /^\d$/.test(text) && Number(text) <= max
      ? Number(text)
      : fallback;
  };
  const selected =
    p.get("area") === "none" ? -1 : index("area", places.length - 1, 0);
  const saved = [
    ...new Set(
      (p.get("saved") ?? "")
        .split(",")
        .filter((s) => /^\d$/.test(s) && Number(s) < places.length)
        .map(Number),
    ),
  ].slice(0, 3);
  const metric = index("metric", 3, 0);
  return {
    selected,
    saved,
    metric,
    quarter: index("quarter", 3, 3),
    wide: selected >= 0 && p.get("detail") === "1",
    compare: p.get("compare") === "1",
    query: (p.get("q") ?? "").slice(0, 80),
    axes: [
      metric < 2 ? metric : index("home", 1, 0),
      metric >= 2 ? metric : index("shop", 1, 0) + 2,
    ],
  };
}
