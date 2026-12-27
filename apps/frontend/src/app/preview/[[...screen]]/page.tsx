import { notFound } from "next/navigation";
import { Suspense } from "react";
import Workspace from "../../../preview/workspace";
import "../../../preview/preview.css";
import "maplibre-gl/dist/maplibre-gl.css";

export const dynamic="force-dynamic";
export const metadata={title:"Loconomy | 로컬 UI 테스트",robots:{index:false,follow:false}};
export default async function Preview({params}:{params:Promise<{screen?:string[]}>}){
  if(process.env.NODE_ENV==="production"||process.env.LOCONOMY_LOCAL_PREVIEW!=="1")notFound();
  const {screen=[]}=await params;
  if(screen.length && !(screen.length===1&&screen[0]==="compare")&&
      !(screen.length===2&&screen[0]==="detail"&&/^demo-[dc][1-6]$/.test(screen[1])))notFound();
  return <Suspense fallback={<p role="status">테스트 화면을 준비하는 중입니다.</p>}><Workspace/></Suspense>;
}
