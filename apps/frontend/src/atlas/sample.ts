import { places, type Series } from "./seongsu";

// 개발 화면을 위한 C 시안 전용 합성 시계열. API 결측값이나 장애를 대체하지 않습니다.
export function sampleSeries(): Series {
  return places.map((_, i) => {
    const baseline = [
      [86, 128, 73, 102, 43, 62, 58, 97][i],
      1476 + i * 39,
      3.2 + i * 0.21,
      43 + i * 4,
    ];
    return baseline.map((base, k) =>
      Array.from({ length: 11 }, (_, j) => {
        const t = j - 7;
        const ratio =
          t === 3
            ? 1
            : 1 +
              (t - 3) * [0.053, 0.009, 0.028, 0.015][k] +
              Math.sin(t * 2.7 + i * 2 + k) * [0.16, 0.035, 0.123, 0.08][k];
        return Number((base * ratio).toFixed(k === 2 ? 1 : 0));
      }),
    );
  });
}
