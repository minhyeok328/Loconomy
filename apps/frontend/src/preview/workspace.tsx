"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState, useRef } from "react";
import { defaultState, decodeState, href, addComparison, formatValue, metricOf, metrics, industries, categoryMetrics,
  type State, type Area, type Snapshot, type MetricCode } from "./model";
import { demoSource } from "./demo-source";
const MapCanvas=dynamic(()=>import("./map-canvas"),{ssr:false,loading:()=> <div className="map-fallback">지도를 준비하고 있습니다…</div>});
type Result={key:string;data?:Snapshot;error?:string};
function observationLabel(a:Area,code:MetricCode){
  const v=metricOf(a,code);
  return <><strong>{formatValue(v,metrics[code].unit,code.includes("store")?"개":"건")}</strong>{v?.status==="OBSERVED"&&v.lowSample&& <span className="tag warn">저표본</span>}</>;
}
function Summary({area,state,full=false}:{area:Area;state:State;full?:boolean}){
  const codes:readonly MetricCode[]=area.kind==="ADMIN_DONG"?[...categoryMetrics.home,...categoryMetrics.business]:categoryMetrics.business;
  return <>
    <div className="eyebrow">{state.period.replace("Q","년 ")}분기 · {area.kind==="ADMIN_DONG"?"가상 행정동":"가상 상권"}</div>
    <h2>{area.name}</h2><p className="muted">{area.district} / 가상 관측</p>
    <div className="metric-grid">{(full?codes:codes.slice(0,area.kind==="ADMIN_DONG"?2:2)).map(code=>
      <div className="metric-card" key={code}><span>{metrics[code].label}</span>{observationLabel(area,code)}</div>)}</div>
    <p className="muted small">업종: {industries[state.industry]} · 실제 거래, 상권·행정 경계가 아닙니다.</p>
  </>;
}
function Legend({state}:{state:State}){
  const {steps,unit}=metrics[state.metric];
  const n=(v:number)=>formatValue({status:"OBSERVED",value:String(v),unit},unit,state.metric.includes("store")?"개":"건");
  return <section className="legend glass" aria-label="지도 범례"><b>{metrics[state.metric].label}</b>
    <div className="legend-grid">{["#bbe5d3","#64c4a5","#1f997d","#156550","#f9fffe","#d3d9dc","#a9a1b5"].map((color,i)=>
      <span key={color}><i style={{background:color}}/>{i===0?n(steps[0])+" 미만 (0 제외)":i===1?n(steps[0])+" ~ "+n(steps[1])+" 미만":i===2?n(steps[1])+" ~ "+n(steps[2])+" 미만":i===3?n(steps[2])+" 이상":i===4?"관측 0":i===5?"자료 없음":"미승인 / 철회"}</span>)}</div>
    <span className="muted small">색상은 테스트 구간입니다. 미제공 사유는 상세에서 확인하세요.</span>
  </section>;
}
export default function Workspace(){
  const path=usePathname(),query=useSearchParams();
  const state=useMemo(()=>decodeState(new URLSearchParams(query.toString())),[query]);
  const detailId=path.startsWith("/preview/detail/")?path.split("/").at(-1):undefined;
  const comparison=path==="/preview/compare";
  const effective=useMemo(()=>detailId?.startsWith("demo-c")&&state.category!=="business"?{...state,category:"business" as const,metric:"estimated_sales_krw" as const}:detailId?.startsWith("demo-d")&&state.category!=="home"?{...state,category:"home" as const,metric:"transaction_count" as const}:state,[state,detailId]);
  const [nonce,setNonce]=useState(0),[result,setResult]=useState<Result|null>(null),[notice,setNotice]=useState(""),[collapsed,setCollapsed]=useState(false);
  const [camera,setCamera]=useState<Pick<State,"lng"|"lat"|"zoom">>({lng:state.lng,lat:state.lat,zoom:state.zoom});
  const cameraTimer=useRef<ReturnType<typeof setTimeout>|null>(null);
  const current=useRef(state);
  const stable=useMemo(()=>({category:effective.category,period:effective.period,industry:effective.industry,metric:effective.metric,scenario:effective.scenario}),[effective.category,effective.period,effective.industry,effective.metric,effective.scenario]);
  const key=JSON.stringify(stable)+nonce;
  useEffect(()=>{current.current=state;},[state]);
  useEffect(()=>{
    function restore(){
      if(cameraTimer.current)clearTimeout(cameraTimer.current);
      const s=decodeState(new URLSearchParams(window.location.search));
      setCamera({lng:s.lng,lat:s.lat,zoom:s.zoom});
    }
    window.addEventListener("popstate",restore);
    return()=>window.removeEventListener("popstate",restore);
  },[]);
  useEffect(()=>{
    const controller=new AbortController();
    demoSource.load({...defaultState,...stable},controller.signal).then(data=>{
      if(!controller.signal.aborted)setResult({key,data});
    }).catch(e=>{if(!controller.signal.aborted)setResult({key,error:e instanceof Error?e.message:"요청 오류"});});
    return()=>controller.abort();
  },[key,stable]);
  useEffect(()=>()=>{if(cameraTimer.current)clearTimeout(cameraTimer.current);},[]);
  const pending=result?.key!==key,error=!pending?result?.error:undefined,data=!pending?result?.data:undefined;
  const all=data?.areas??[],visible=all.filter(a=>a.kind===(effective.category==="home"?"ADMIN_DONG":"COMMERCIAL_DISTRICT"));
  const searched=visible.filter(a=>(a.name+" "+a.district).includes(state.q.trim()));
  const selected=all.find(a=>a.id===(detailId??state.selected));
  const compared=state.compare.map(id=>all.find(a=>a.id===id)).filter((a):a is Area=>!!a);
  const compatible=compared.length>=2&&compared.every(a=>a.kind===compared[0].kind);
  const update=(patch:Partial<State>)=>{
    if(cameraTimer.current){clearTimeout(cameraTimer.current);cameraTimer.current=null;}
    const next={...current.current,...camera,...patch};current.current=next;
    window.history.replaceState(null,"",href(path,next));
  };
  function move(view:Pick<State,"lng"|"lat"|"zoom">){
    setCamera(view);
    if(cameraTimer.current)clearTimeout(cameraTimer.current);
    cameraTimer.current=setTimeout(()=>{const next={...current.current,...view};current.current=next;
      window.history.replaceState(null,"",href(window.location.pathname,next));},180);
  }
  function select(a:Area,center=false){
    setCollapsed(false);setNotice("");
    if(center){const view={lng:a.point[0],lat:a.point[1],zoom:Math.max(camera.zoom,11.8)};setCamera(view);update({...view,selected:a.id});}
    else update({selected:a.id});
  }
  function compare(a:Area){
    const next=addComparison(state.compare,a,all);
    if(next.error){setNotice(next.error);return;}setNotice("");update({compare:next.ids});
  }
  const destination=(p:string,patch:Partial<State>={})=>href(p,{...state,...camera,...patch});
  const previewBadge=<span className="badge">로컬 테스트 · 가상 데이터</span>;
  return <main className="loconomy">
    <div className="map-space"><MapCanvas state={{...effective,...camera}} areas={searched} select={a=>select(a)} move={move} collapsed={collapsed}/></div>
    <header className="top glass">
      <div className="brand"><span className="brand-mark" aria-hidden>◈</span><div><strong>Loconomy<span className="brand-dot">.</span></strong><small>동네를 이해하는 지도</small></div></div>
      <nav aria-label="지도 카테고리" className="tabs">
        <button aria-pressed={effective.category==="home"} onClick={()=>update({category:"home",metric:"transaction_count",selected:""})}>아파트</button>
        <button disabled title="후속 자료 범위입니다">오피스텔</button><button disabled title="후속 자료 범위입니다">빌라</button>
        <button aria-pressed={effective.category==="business"} onClick={()=>update({category:"business",metric:"estimated_sales_krw",selected:""})}>상권</button>
      </nav>{previewBadge}
    </header>
    <div className="workspace-label"><span>예시 지도 · 실제 서울 경계 아님</span></div>
    <aside className={"side glass "+(collapsed?"collapsed":"")} aria-label="지역 검색과 선택">
      <div className="side-heading"><div><span className="eyebrow">OBSERVE THE CITY</span><h1>지역 탐색</h1></div>
      <button type="button" className="icon" aria-label={collapsed?"패널 펼치기":"패널 접기"} onClick={()=>setCollapsed(!collapsed)}>{collapsed?"＋":"−"}</button></div>
      {!collapsed&&<>
        <label className="field">지역명 검색<input value={state.q} maxLength={80} placeholder="예: 가온동, 가상 서부구" onChange={e=>update({q:e.target.value})}/></label>
        <div className="filters"><label className="field">기준 분기<select aria-label="기준 분기" value={state.period} onChange={e=>update({period:e.target.value as State["period"]})}><option value="2024Q4">2024년 4분기</option><option value="2024Q3">2024년 3분기</option></select></label>
        <label className="field">표시 지표<select aria-label="표시 지표" value={effective.metric} onChange={e=>update({metric:e.target.value as MetricCode})}>{categoryMetrics[effective.category].map(code=><option key={code} value={code}>{metrics[code].label}</option>)}</select></label></div>
        {effective.category==="business"&&<label className="field">업종<select aria-label="업종" value={state.industry} onChange={e=>update({industry:e.target.value as State["industry"]})}>{Object.entries(industries).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>}
        <div className="list-heading"><b>탐색 결과</b><small>{pending?"불러오는 중":searched.length+"곳"}</small></div>
        <div className="results" aria-live="polite">
          {pending?<p role="status" className="message">테스트 자료 불러오는 중…</p>:error?<div role="alert" className="message"><b>조회에 실패했습니다.</b><p>{error}</p><button className="secondary" onClick={()=>setNonce(n=>n+1)}>다시 시도</button></div>:!searched.length?<p className="message">조건에 맞는 지역이 없습니다.</p>:searched.map(a=>
            <button className={"result "+(state.selected===a.id?"selected":"")} key={a.id} onClick={()=>select(a,true)}>
              <span><b>{a.name}</b><small>{a.district}</small></span><span>{observationLabel(a,effective.metric)}</span>
            </button>)}
        </div>
        {selected&&!detailId&&<section className="selected-info"><Summary area={selected} state={effective}/>
          <div className="actions"><Link className="primary" href={destination("/preview/detail/"+selected.id,{selected:selected.id})}>상세 분석</Link><button className="secondary" onClick={()=>compare(selected)}>{state.compare.includes(selected.id)?"비교함에 담김":"＋ 비교 추가"}</button></div>
        </section>}
        <details className="scenario"><summary>테스트 상태 확인</summary><label className="field">응답 시나리오<select aria-label="응답 시나리오" value={state.scenario} onChange={e=>update({scenario:e.target.value as State["scenario"]})}><option value="normal">정상</option><option value="slow">지연</option><option value="empty">빈 응답</option><option value="error">오류</option></select></label></details>
      </>}
    </aside>
    <Legend state={effective}/>
    <button className="reset glass" type="button" aria-label="지도 위치 초기화" onClick={()=>{setCamera({lng:defaultState.lng,lat:defaultState.lat,zoom:defaultState.zoom});update({lng:defaultState.lng,lat:defaultState.lat,zoom:defaultState.zoom});}}>◎ 지도 초기화</button>
    <section className="compare-tray glass" aria-label="비교함">
      <div><strong>비교함 <span className="count">{state.compare.length}/3</span></strong><small>동일 유형 · 최대 세 곳</small></div>
      <div className="chips">{state.compare.length===0?<span className="muted">관심 지역을 담아보세요.</span>:state.compare.map(id=>
        <span className="chip" key={id}>{all.find(a=>a.id===id)?.name??id}<button aria-label={(all.find(a=>a.id===id)?.name??id)+" 비교 제거"} onClick={()=>update({compare:state.compare.filter(x=>x!==id)})}>×</button></span>)}</div>
      {compatible?<Link className="primary" href={destination("/preview/compare")}>비교하기</Link>:<button className="primary" disabled>비교하기</button>}
      {notice&&<p className="notice" role="alert">{notice}</p>}
    </section>
    {(detailId||comparison)&&<section className="overlay" aria-label={comparison?"비교 분석":"상세 분석"}>
      <div className="overlay-header"><div>{previewBadge}<h1>{comparison?"지역 비교":"지역 상세"}</h1></div>
        <Link className="secondary" href={destination("/preview")}>← 지도 돌아가기</Link></div>
      {pending?<p role="status">관측 자료를 불러오는 중입니다…</p>:error?<p role="alert">조회 실패: {error}</p>:comparison?(
        compatible?<><p className="muted">같은 유형 · {state.period} · {industries[state.industry]} · {data?.boundaryVersion}</p>
        <div className="table-scroll"><table><caption>가상 관측값 비교 (결측·미승인 제외)</caption><thead><tr><th scope="col">관측 지표</th>{compared.map(a=><th scope="col" key={a.id}>{a.name}</th>)}</tr></thead><tbody>{(compared[0].kind==="ADMIN_DONG"?[...categoryMetrics.home,...categoryMetrics.business]:categoryMetrics.business).map(code=><tr key={code}><th scope="row">{metrics[code].label}</th>{compared.map(a=><td key={a.id}>{observationLabel(a,code)}</td>)}</tr>)}</tbody></table></div>
        </>:<p role="alert">동일 유형의 대상 두 곳 이상을 선택해야 합니다.</p>
      ):selected?<><Summary area={selected} state={effective} full/>
        <button className="secondary" onClick={()=>compare(selected)}>{state.compare.includes(selected.id)?"비교함에 담김":"＋ 비교 추가"}</button>{notice&&<p role="alert">{notice}</p>}
        <h3>분기별 관측 흐름 · {metrics[effective.metric].label}</h3>
        <div className="trend">{selected.trend?.map(({period,value})=>{
          const observed=value.status==="OBSERVED";const max=Math.max(1,...(selected.trend??[]).map(t=>t.value.status==="OBSERVED"?Number(t.value.value):0));
          return <div key={period}><span>{period}</span><span className="bar-track">{observed&&<i style={{width:(Number(value.value)/max*100)+"%"}}/>}</span><b>{formatValue(value,metrics[effective.metric].unit,effective.metric.includes("store")?"개":"건")}</b></div>;
        })}</div>
        <div className="unavailable"><b>실거래 건별 자료 · 유동인구 · 예측</b><p>미제공 — 승인된 자료 및 분석 경계가 준비되지 않았습니다. 테스트 숫자로 대신 표시하지 않습니다.</p></div>
      </>:<p role="alert">해당 가상 지역의 관측 자료를 찾을 수 없습니다.</p>}
      <p className="muted small">로컬 화면 검증용 합성자료입니다. 실제 의사결정에 사용할 수 없습니다.</p>
    </section>}
  </main>;
}
