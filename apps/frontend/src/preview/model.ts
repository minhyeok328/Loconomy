import type { Feature, Geometry } from "geojson";

export const industries = { CS100001: "한식 음식점", CS200028: "미용실", CS100010: "커피·음료" } as const;
export type Industry = keyof typeof industries;
export const metrics = {
  transaction_count: { label: "아파트 거래량", unit: "COUNT", steps: [10, 30, 60] },
  median_price_per_sqm_krw: { label: "면적당 매매가격 중앙값", unit: "KRW/m2", steps: [6_000_000, 10_000_000, 15_000_000] },
  estimated_sales_krw: { label: "추정 매출", unit: "KRW", steps: [50_000_000, 100_000_000, 200_000_000] },
  store_count: { label: "점포 수", unit: "COUNT", steps: [10,30,60] },
  opening_store_count: { label: "개업 점포", unit: "COUNT", steps: [1,3,6] },
  closing_store_count: { label: "폐업 점포", unit: "COUNT", steps: [1,3,6] },
} as const;
export type MetricCode = keyof typeof metrics;
export type Unit = "KRW"|"KRW/m2"|"COUNT";
export type Value = {status:"OBSERVED";value:string;unit:Unit;lowSample?:boolean} |
  {status:"MISSING"|"WITHHELD"|"WITHDRAWN";value:null;reason:string};
export type Area = {id:string; kind:"ADMIN_DONG"|"COMMERCIAL_DISTRICT"; name:string; district:string; featureId:string;
  point:[number,number]; geometry:Feature<Geometry>; values:Partial<Record<MetricCode,Value>>;
  trend?:{period:string;value:Value}[]};
export type Snapshot = {mode:"test"|"approved"; period:string; boundaryVersion:string; context:string; areas:Area[]};
export type State = {category:"home"|"business"; industry:Industry; metric:MetricCode; period:"2024Q3"|"2024Q4";
  q:string; compare:string[]; selected:string; lng:number;lat:number;zoom:number;scenario:"normal"|"empty"|"error"|"slow"};
export const defaultState:State = {category:"home", industry:"CS100001",metric:"transaction_count",period:"2024Q4",
  q:"",compare:[],selected:"",lng:126.98,lat:37.55,zoom:11.1,scenario:"normal"};
export const categoryMetrics = {home:["transaction_count","median_price_per_sqm_krw"],business:["estimated_sales_krw","store_count","opening_store_count","closing_store_count"]} as const;
function safeNumber(raw:string|null, fallback:number,min:number,max:number){const n=raw===null?fallback:Number(raw);return Number.isFinite(n)?Math.max(min,Math.min(max,n)):fallback;}
function validId(s:string){return /^(demo-[dc][1-9]|[1-9][0-9]{0,18})$/.test(s);}
export function decodeState(params:URLSearchParams):State {
  const category=params.get("category")==="business"?"business":"home";
  const chosen=params.get("metric");
  const metric=(categoryMetrics[category] as readonly string[]).includes(chosen??"")?chosen as MetricCode:categoryMetrics[category][0];
  const ind=params.get("industry")??"";
  const compare=[...new Set((params.get("compare")??"").split(",").filter(validId))].slice(0,3);
  const selected=params.get("selected")??"";
  const scenario=params.get("scenario");
  return {category,industry: Object.hasOwn(industries,ind)?ind as Industry:defaultState.industry,
    metric,period:params.get("period")==="2024Q3"?"2024Q3":"2024Q4",q:(params.get("q")??"").slice(0,80),
    compare,selected:validId(selected)?selected:"",lng:safeNumber(params.get("lng"),defaultState.lng,126.6,127.3),
    lat:safeNumber(params.get("lat"),defaultState.lat,37.3,37.8),zoom:safeNumber(params.get("zoom"),defaultState.zoom,9,15),
    scenario:scenario==="empty"||scenario==="error"||scenario==="slow"?scenario:"normal"};
}
export function href(path:string,state:State){
  const p=new URLSearchParams({category:state.category,industry:state.industry,metric:state.metric,period:state.period,
    q:state.q,compare:state.compare.join(","),selected:state.selected,lng:String(state.lng),lat:String(state.lat),
    zoom:String(state.zoom),scenario:state.scenario});
  return path+"?"+p.toString();
}
export function addComparison(ids:string[], area:Area, areas:Area[]):{ids:string[];error?:string}{
  if(ids.includes(area.id))return {ids};
  if(ids.some(id=> !areas.some(a=>a.id===id&&a.kind===area.kind)))return {ids,error:"동일 유형의 대상만 비교할 수 있습니다."};
  if(ids.length>=3)return {ids,error:"최대 3개까지 비교할 수 있습니다."};
  return {ids:[...ids,area.id]};
}
export function metricOf(area:Area,code:MetricCode){return area.values[code];}
export function formatValue(v:Value|undefined,unit:Unit,countSuffix="건"):string{
  if(!v)return "미제공";
  if(v.status!=="OBSERVED")return v.reason;
  const [whole,fraction]=v.value.split(".");
  const digits=whole.replace(/\B(?=(\d{3})+(?!\d))/g,",")+(fraction?"."+fraction:"");
  return digits+(unit==="COUNT"?countSuffix:unit==="KRW/m2"?"원/㎡":"원");
}
export function colorFor(v:Value|undefined,code:MetricCode):string{
  if(!v||v.status==="MISSING")return "#d3d9dc";
  if(v.status!=="OBSERVED")return "#a9a1b5";
  const n=Number(v.value); if(n===0)return "#f9fffe";
  const idx=metrics[code].steps.filter(x=>n>=x).length;
  return ["#bbe5d3","#64c4a5","#1f997d","#156550"][idx];
}
export interface ObservationSource { load(state:State,signal:AbortSignal):Promise<Snapshot> }
