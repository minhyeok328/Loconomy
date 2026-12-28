import { describe, expect, test } from "vitest";
import { customizeBright } from "../../src/atlas/bright";
import { sampleSeries } from "../../src/atlas/sample";
import { period, places, readView, series } from "../../src/atlas/seongsu";

describe("Loconomy 성수 지도", () => {
  test("상세와 비교 URL에서 대상, 지표, 중복과 범위를 검사한다", () => {
    const view = readView(
      new URLSearchParams(
        "area=2&detail=1&metric=3&home=1&quarter=0&saved=2,2,9,1,7,5&compare=1",
      ),
    );
    expect(view).toMatchObject({
      selected: 2,
      wide: true,
      axes: [1, 3],
      quarter: 0,
      saved: [2, 1, 7],
      compare: true,
    });
    expect(
      readView(new URLSearchParams("area=none&detail=1&quarter=9&metric=5")),
    ).toMatchObject({ selected: -1, wide: false, quarter: 3, metric: 0 });
  });
  test("선택 분기를 끝으로 지도, 표와 차트의 8분기를 맞춘다", () => {
    const data = sampleSeries();
    expect(data).toHaveLength(places.length);
    for (const [id, metrics] of data.entries()) {
      for (const [k, values] of metrics.entries()) {
        for (let q = 0; q < 4; q++) {
          const trend = series(data, id, k, q);
          expect(trend).toHaveLength(8);
          expect(trend.at(-1)).toBe(values[q + 7]);
          expect(trend.every(Number.isFinite)).toBe(true);
        }
      }
    }
    expect(period(-7)).toBe("2022년 2분기");
    expect(period(3)).toBe("2024년 4분기");
    expect(series([], 0, 0, 3)).toEqual([]);
  });
  test("Bright의 원본 소스와 출처를 보존하고 C안의 색상과 한글 지명을 적용한다", () => {
    const style = customizeBright({
      version: 8,
      sources: { base: { type: "vector", attribution: "OSM" } },
      layers: [
        { id: "water", type: "fill", source: "base" },
        {
          id: "label_other",
          type: "symbol",
          source: "base",
          layout: { "text-field": ["get", "name:nonlatin"] },
        },
      ],
    });
    expect(style.sources.base).toMatchObject({ attribution: "OSM" });
    expect(style.layers[0].paint).toMatchObject({ "fill-color": "#9ed7eb" });
    expect(style.layers[1]).toMatchObject({
      layout: {
        "text-field": [
          "coalesce",
          ["get", "name:ko"],
          ["get", "name"],
          ["get", "name_en"],
        ],
      },
    });
  });
});
