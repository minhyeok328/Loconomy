import type { Feature, Geometry } from "geojson";
import { categoryMetrics, type Area, type MetricCode, type ObservationSource, type State, type Unit, type Value } from "./model";
const names=["가온동","해뜰동","푸른동","물빛동","온새미동","별숲동"];
const centers:[number,number][]=[[126.916,37.585],[126.98,37.585],[127.044,37.585],[126.916,37.527],[126.98,37.527],[127.044,37.527]];
const districts=["가상 서부구","가상 중앙구","가상 동부구"];
const observation=(value:number,unit:Unit,lowSample=false):Value=>({status:"OBSERVED",value:String(value),unit,lowSample});
const missing:Value={status:"MISSING",value:null,reason:"자료 없음"};
const withheld:Value={status:"WITHHELD",value:null,reason:"미승인"};
function valueFor(index:number,code:MetricCode,state:State,quarter=state.period):Value{
  const prior=quarter==="2024Q3",i=index+(state.industry==="CS200028"?1:state.industry==="CS100010"?2:0);
  if(index===5)return withheld;
  if(index===4)return missing;
  switch(code){
    case "transaction_count":return observation([68,31,12,0][index]+(prior&&index!==3?6:0),"COUNT",index===2);
    case "median_price_per_sqm_krw":return index===3?missing:observation([13_400_000,9_200_000,6_850_000][index]-(prior?400_000:0),"KRW/m2",index===2);
    case "estimated_sales_krw":return observation((i+1)*(prior?36_000_000:49_000_000),"KRW");
    case "store_count":return observation([7,18,31,47][index]+i,"COUNT");
    case "opening_store_count":return observation(index+1,"COUNT");
    case "closing_store_count":return observation(index===0?0:i,"COUNT");
  }
}
function area(index:number,state:State,business:boolean):Area{
  const id="demo-"+(business?"c":"d")+(index+1);
  const point=centers[index];
  const [x,y]=point, dx=business?.018:.028,dy=business?.015:.023;
  const ring=[[x-dx,y-dy],[x+dx*.65,y-dy],[x+dx,y+dy*.45],[x+dx*.3,y+dy],[x-dx*.7,y+dy],[x-dx,y-dy]];
  const geometry:Feature<Geometry>={type:"Feature",id,geometry:{type:"Polygon",coordinates:[ring]},properties:{feature_id:id}};
  const codes=business?categoryMetrics.business:[...categoryMetrics.home,...categoryMetrics.business];
  return {id,kind:business?"COMMERCIAL_DISTRICT":"ADMIN_DONG",name:names[index]+(business?" 상권":""),district:districts[index%3],featureId:id,point,
    geometry,values:Object.fromEntries(codes.map(c=>[c,valueFor(index,c,state)])),
    trend:(["2024Q3","2024Q4"] as const).map(period=>({period,value:valueFor(index,state.metric,state,period)}))};
}
function delay(ms:number,signal:AbortSignal){return new Promise<void>((resolve,reject)=>{
  if(signal.aborted){reject(signal.reason);return;}const timer=setTimeout(done,ms);
  function done(){signal.removeEventListener("abort",abort);resolve();}
  function abort(){clearTimeout(timer);reject(signal.reason);}
  signal.addEventListener("abort",abort,{once:true});
});}
export const demoSource:ObservationSource={async load(state,signal){
  await delay(state.scenario==="slow"?1600:120,signal);
  if(state.scenario==="error")throw new Error("가상 API 응답 오류");
  const areas=state.scenario==="empty"?[]:[...names.map((_,i)=>area(i,state,false)),...names.map((_,i)=>area(i,state,true))];
  return {mode:"test",period:state.period,boundaryVersion:"demo-not-geographic-v1",context:"DEMO_ONLY",areas};
}};
