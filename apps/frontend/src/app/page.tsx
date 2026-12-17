import { isReady } from "../lib/status";

export const dynamic = "force-dynamic";

async function apiIsReady() {
  // Server-only: never expose the internal URL as a NEXT_PUBLIC variable.
  const internal = process.env.LOCONOMY_API_INTERNAL_URL ?? "http://127.0.0.1:8000";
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

export default async function Home() {
  const ready = await apiIsReady();
  return (
    <main>
      <h1>Loconomy 개발 환경</h1>
      <p data-api-status={ready ? "ready" : "unavailable"}>
        {ready ? "API와 데이터베이스가 연결되었습니다." : "API 연결을 기다리고 있습니다."}
      </p>
      <p>지도와 분석 기능은 아직 제공하지 않습니다.</p>
    </main>
  );
}
