import { describe, expect, test } from "vitest";
import { decodeState, href, addComparison, defaultState, formatValue, metricOf } from "../../src/preview/model";
import { demoSource } from "../../src/preview/demo-source";
import { parseApiMetric, checkedMapEntries } from "../../src/preview/api-adapter";

describe("local observation preview", () => {
  test("URL restores view, filters, selection and valid comparison IDs", () => {
    const state = { ...defaultState, category: "business" as const, metric: "estimated_sales_krw" as const, industry: "CS200028" as const,
      selected: "demo-c1", compare: ["demo-c1","demo-c2"], zoom: 13, lng: 126.97, lat: 37.54, q: "가온" };
    expect(decodeState(new URL(href("/preview/detail/demo-c1", state), "http://localhost").searchParams)).toEqual(state);
    expect(decodeState(new URLSearchParams("period=2025Q1&category=bad&compare=demo-d1,demo-d1,demo-d2,demo-d3,demo-d4&zoom=NaN")).period).toBe("2024Q4");
    expect(decodeState(new URLSearchParams("compare=demo-d1,demo-d1,demo-d2,demo-d3,demo-d4")).compare).toEqual(["demo-d1","demo-d2","demo-d3"]);
  });
  test("comparisons enforce kind compatibility and max three", async () => {
    const snapshot = await demoSource.load(defaultState, new AbortController().signal);
    const areas = snapshot.areas;
    expect(addComparison(["demo-d1"], areas[0], areas)).toEqual({ids: ["demo-d1"]});
    expect(addComparison(["demo-d1","demo-d2","demo-d3"], areas[3], areas).error).toContain("최대 3");
    expect(addComparison(["demo-c1"], areas[0], areas).error).toContain("동일");
  });
  test("zero is observed while absence and withheld stay explicit", async () => {
    const data = await demoSource.load(defaultState,new AbortController().signal);
    const m = data.areas.map(a=>metricOf(a,"transaction_count"));
    expect(m.some(v=>v?.status==="OBSERVED" && v.value==="0")).toBe(true);
    expect(formatValue({status:"MISSING",value:null,reason:"자료 없음"},"COUNT")).toBe("자료 없음");
    expect(formatValue({status:"WITHHELD",value:null,reason:"미승인"},"COUNT")).toBe("미승인");
    expect(formatValue({status:"OBSERVED",value:"0",unit:"COUNT"},"COUNT")).toBe("0건");
  });
  test("demo uses fictional IDs and supports deterministic empty or error", async () => {
    const abort = new AbortController().signal;
    expect((await demoSource.load({...defaultState, scenario:"empty"},abort)).areas).toEqual([]);
    await expect(demoSource.load({...defaultState, scenario:"error"},abort)).rejects.toThrow();
    expect((await demoSource.load(defaultState,abort)).areas.every(a=>a.id.startsWith("demo-"))).toBe(true);
  });
  const lineage = {publication_id:"1",dataset_version:"2",metric_version:"v1",boundary_version:"b1",
    spatial_basis:"HISTORICAL",as_of_at:"2024-12-31T00:00:00Z",published_at:"2026-01-01T00:00:00Z"};
  const metric = {period:"2024Q4",metric_code:"transaction_count",unit:"COUNT",period_status:"COMPLETE",quality_flags:[],
    source_keys:["R-APT"],lineage,value_status:"OBSERVED",value:"0",missing_reason:null,property_type:"APARTMENT"};
  test("API rejects wrong scope, unapproved values and geometry-version mismatch",()=>{
    expect(parseApiMetric(metric,defaultState,"b1").value).toBe("0");
    expect(()=>parseApiMetric({...metric,period:"2024Q3"},defaultState,"b1")).toThrow();
    expect(()=>parseApiMetric({...metric,lineage:{...lineage,boundary_version:"old"}},defaultState,"b1")).toThrow();
    expect(()=>parseApiMetric({...metric,value_status:"WITHHELD",value:"150"},defaultState,"b1")).toThrow();
    expect(()=>checkedMapEntries({period:"2024Q4",boundary_version:"b1",spatial_basis:"HISTORICAL",context:"test",metric_code:"transaction_count",
      entries:[{subject_id:"1",feature_id:"wrong",metric}]},{boundary_version:"b1",spatial_basis:"HISTORICAL",features:[]},defaultState)).toThrow();
  });
});