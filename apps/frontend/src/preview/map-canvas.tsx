"use client";
import { useEffect, useMemo, useState } from "react";
import Map, { Source, Layer, Marker, NavigationControl, type MapLayerMouseEvent } from "react-map-gl/maplibre";
import type { StyleSpecification } from "maplibre-gl";
import type { FeatureCollection } from "geojson";
import { colorFor, metricOf, type Area, type State } from "./model";

const style:StyleSpecification={version:8,sources:{},layers:[{id:"plain",type:"background",paint:{"background-color":"#e7eeea"}}]};
export default function MapCanvas({state,areas,select,move,collapsed}:{state:State;areas:Area[];select:(area:Area)=>void;move:(p:Pick<State,"lng"|"lat"|"zoom">)=>void;collapsed:boolean}){
  const [broken,setBroken]=useState(false);
  const [viewport,setViewport]=useState({width:0,height:0});
  useEffect(()=>{
    const sync=()=>setViewport({width:window.innerWidth,height:window.innerHeight});
    sync();window.addEventListener("resize",sync);
    return()=>window.removeEventListener("resize",sync);
  },[]);
  const padding=viewport.width>0&&viewport.width<=740?{top:125,bottom:Math.min(viewport.height-210,collapsed?170:viewport.height*.43+103),left:0,right:85}:{top:0,bottom:0,left:0,right:0};
  const data=useMemo<FeatureCollection>(()=>({type:"FeatureCollection",features:areas.map(a=>({
    ...a.geometry,properties:{...a.geometry.properties,feature_id:a.featureId,subject_id:a.id,fill:colorFor(metricOf(a,state.metric),state.metric),selected:a.id===state.selected}
  }))}),[areas,state.metric,state.selected]);
  if(broken)return <div className="map-fallback"><strong>이 브라우저에서는 지도를 그릴 수 없습니다.</strong><p>검색 결과 목록에서 지역을 선택하거나 상세로 이동하세요.</p></div>;
  function click(e:MapLayerMouseEvent){const id=e.features?.[0]?.properties?.subject_id;const selected=areas.find(a=>a.id===id);if(selected)select(selected);}
  return <Map longitude={state.lng} latitude={state.lat} zoom={state.zoom}
    padding={padding} onMove={e=>move({lng:e.viewState.longitude,lat:e.viewState.latitude,zoom:e.viewState.zoom})}
    mapStyle={style} minZoom={9} maxZoom={15} renderWorldCopies={false} dragRotate={false}
    maxBounds={[[126.55,37.25],[127.45,37.86]]} touchPitch={false} attributionControl={false}
    onError={()=>setBroken(true)} onClick={click} interactiveLayerIds={["zones-fill"]}
    onMouseEnter={e=>{e.target.getCanvas().style.cursor="pointer";}} onMouseLeave={e=>{e.target.getCanvas().style.cursor="";}}
    style={{width:"100%",height:"100%"}}>
    <Source id="test-zones" type="geojson" data={data} promoteId="feature_id">
      <Layer id="zones-fill" type="fill" paint={{"fill-color":["get","fill"],"fill-opacity":0.87}}/>
      <Layer id="zones-outline" type="line" paint={{"line-color":["case",["get","selected"],"#0b5545","#72928a"],"line-width":["case",["get","selected"],3,1.4]}}/>
    </Source>
    {areas.map(a=><Marker key={a.id} longitude={a.point[0]} latitude={a.point[1]} anchor="center">
      <button type="button" className={"zone-label "+(state.selected===a.id?"active":"")} aria-label={"지도에서 "+a.name+" 선택"} onClick={e=>{e.stopPropagation();select(a);}}>{a.name}</button>
    </Marker>)}
    <NavigationControl position="bottom-right" showCompass={false}/>
  </Map>;
}
