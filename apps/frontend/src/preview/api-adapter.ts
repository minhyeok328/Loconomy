/** Consumer boundary for a future approved transport. No fallback to fake data. */
import { z } from "zod";
import { metrics, type State, type Value } from "./model";
const id=z.string().regex(/^[1-9][0-9]{0,18}$/);
const code=z.string().min(1).max(80);
const lineage=z.object({publication_id:id,dataset_version:id,metric_version:code,boundary_version:code,
  spatial_basis:z.literal("HISTORICAL"),as_of_at:z.iso.datetime({offset:true}),published_at:z.iso.datetime({offset:true})});
const metricSchema=z.object({period:z.string(),metric_code:z.string(),unit:z.enum(["COUNT","KRW","KRW/m2"]),
  value_status:z.enum(["OBSERVED","MISSING","WITHHELD","WITHDRAWN"]),
  value:z.string().regex(/^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/).nullable().optional(),
  missing_reason:z.string().nullable().optional(),lineage:lineage.nullable().optional(),
  period_status:z.enum(["COMPLETE","PARTIAL","UNKNOWN"]),quality_flags:z.array(z.enum(["LOW_SAMPLE","PARTIAL"])),
  property_type:z.string().optional(),industry_code:z.string().optional()});
export function parseApiMetric(input:unknown,state:State,boundary:string):Value{
  const m=metricSchema.parse(input);
  if(m.period!==state.period||m.metric_code!==state.metric||m.unit!==metrics[state.metric].unit||
    (state.category==="home"?m.property_type!=="APARTMENT"||m.industry_code!==undefined:m.industry_code!==state.industry||m.property_type!==undefined))throw Error("지표 범위 불일치");
  if(m.lineage && m.lineage.boundary_version!==boundary)throw Error("공간 버전 불일치");
  if(m.value_status==="OBSERVED"){
    if(!m.lineage||m.missing_reason!==null||typeof m.value!=="string"||!Number.isFinite(Number(m.value))||
      Number(m.value)<0||(m.unit==="COUNT"&&!/^(0|[1-9][0-9]*)$/.test(m.value)))throw Error("유효하지 않은 관측값");
    return {status:"OBSERVED",value:m.value,unit:m.unit,lowSample:m.quality_flags.includes("LOW_SAMPLE")};
  }
  if(m.value!=null||!m.missing_reason)throw Error("미제공 항목 값 노출");
  return {status:m.value_status,value:null,reason:m.value_status==="MISSING"?"자료 없음":m.value_status==="WITHDRAWN"?"게시 철회":"미승인"};
}
const mapResponse=z.object({period:z.string(),boundary_version:code,spatial_basis:z.literal("HISTORICAL"),context:z.string().min(1),metric_code:z.string(),
  entries:z.array(z.object({subject_id:id,feature_id:code,metric:z.unknown()}))});
const boundaryResponse=z.object({boundary_version:code,spatial_basis:z.literal("HISTORICAL"),features:z.array(z.object({
  id:code,properties:z.object({feature_id:code,subject_id:id,kind:z.enum(["ADMIN_DONG","COMMERCIAL_DISTRICT"]),name:z.string().min(1)})}))});
export function checkedMapEntries(input:unknown,geometry:unknown,state:State){
  const m=mapResponse.parse(input),g=boundaryResponse.parse(geometry);
  if(m.period!==state.period||m.metric_code!==state.metric||m.boundary_version!==g.boundary_version)throw Error("지도 경계/기간 불일치");
  const ids=new Map(g.features.map(f=>[f.id,f.properties]));
  if(ids.size!==g.features.length||g.features.some(f=>f.id!==f.properties.feature_id))throw Error("중복/불일치 객체 ID");
  const seen=new Set<string>();
  return m.entries.map(e=>{
    const p=ids.get(e.feature_id);
    if(!p||p.subject_id!==e.subject_id||seen.has(e.feature_id)||p.kind!==(state.category==="home"?"ADMIN_DONG":"COMMERCIAL_DISTRICT"))throw Error("객체 매핑 불일치");
    seen.add(e.feature_id);
    return {id:e.subject_id,featureId:e.feature_id,value:parseApiMetric(e.metric,state,m.boundary_version)};
  });
}
export type ApprovedTransport=(path:string,query:URLSearchParams,signal:AbortSignal)=>Promise<unknown>;
export async function readApprovedMap(transport:ApprovedTransport,geometry:unknown,state:State,signal:AbortSignal){
  const query=new URLSearchParams({period:state.period,level:state.category==="home"?"ADMIN_DONG":"COMMERCIAL_DISTRICT",metric:state.metric,spatial_basis:"HISTORICAL"});
  if(state.category==="home")query.set("property_type","APARTMENT");else query.set("industry_code",state.industry);
  const raw=await transport("/map/metrics",query,signal);
  return checkedMapEntries(raw,geometry,state);
}
