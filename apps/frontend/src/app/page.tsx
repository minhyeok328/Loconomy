import { isReady } from "../lib/status";
import { Suspense } from "react";
import Atlas from "../atlas/atlas";
import { sampleSeries } from "../atlas/sample";
import "maplibre-gl/dist/maplibre-gl.css";
import "../atlas/atlas.css";

export const dynamic = "force-dynamic";

async function apiIsReady() {
  // Server-only: never expose the internal URL as a NEXT_PUBLIC variable.
  const internal =
    process.env.LOCONOMY_API_INTERNAL_URL ?? "http://127.0.0.1:8000";
  try {
    const response = await fetch(new URL("/readyz", internal), {
      cache: "no-store",
      signal: AbortSignal.timeout(2_000),
    });
    return response.ok && isReady(await response.json());
  } catch {
    return false;
  }
}

async function ApiStatus() {
  const ready = await apiIsReady();
  return (
    <p hidden data-api-status={ready ? "ready" : "unavailable"}>
      {ready
        ? "API와 데이터베이스가 연결되었습니다."
        : "API 연결을 기다리고 있습니다."}
    </p>
  );
}

export default function Home() {
  return (
    <>
      <Suspense fallback={<p>성수동 지도를 준비하고 있습니다…</p>}>
        <Atlas
          data={process.env.NODE_ENV === "development" ? sampleSeries() : []}
        />
      </Suspense>
      <Suspense>
        <ApiStatus />
      </Suspense>
    </>
  );
}
