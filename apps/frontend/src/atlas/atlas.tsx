"use client";
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import {
  places,
  station,
  district,
  readView,
  format,
  series,
  period,
  labels,
  type Series,
} from "./seongsu";
import { Icon, Logo } from "./icon";
import AnalysisPanel, { Chart, MetricOptions } from "./analysis-panel";

const CityMap = dynamic(() => import("./city-map"), { ssr: false });
function viewCamera(p: URLSearchParams, width: number) {
  const fallback = width <= 680 ? 13.7 : width < 1200 ? 14.15 : 14.55;
  const read = (key: string, min: number, max: number, def: number) => {
    const n = Number(p.get(key));
    return n >= min && n <= max ? n : def;
  };
  return {
    longitude: read("lng", 126.5, 127.5, station.longitude),
    latitude: read("lat", 37.2, 37.9, station.latitude),
    zoom: read("zoom", 9, 19, fallback),
  };
}
function update(patch: Record<string, string | number>, push = false) {
  const url = new URL(location.href);
  for (const [key, value] of Object.entries(patch))
    url.searchParams.set(key, String(value));
  if (push) history.pushState(null, "", url);
  else history.replaceState(null, "", url);
}
export default function Atlas({ data }: { data: Series }) {
  const params = useSearchParams();
  const {
    selected: id,
    metric: m,
    quarter: q,
    saved,
    compare,
    query,
    wide,
    axes,
  } = readView(params);
  const [{ w, h }, viewport] = useState({ w: 0, h: 0 });
  const [folded, fold] = useState(false),
    [listing, list] = useState(false);
  const [heights, setHeights] = useState<number[]>([]),
    [dragging, drag] = useState(false);
  const [message, notify] = useState("");
  const search = useRef<HTMLInputElement>(null);
  const sample = data.length > 0;
  const narrow = w <= 940,
    mobile = w <= 680;
  const camera = viewCamera(params, w);
  const max = Math.max(200, h - (mobile ? 135 : narrow ? 158 : 110)),
    min = Math.min(max, wide ? 215 : 238);
  const initial = wide
    ? mobile
      ? Math.min(h * 0.56, 474)
      : Math.min(h * 0.48, 364)
    : mobile
      ? Math.min(356, h * 0.49)
      : 552;
  const height = Math.round(
    Math.min(max, Math.max(min, heights[+wide] ?? initial)),
  );
  const side = folded || narrow ? 0 : w <= 1120 ? 288 : 330;
  const bottom =
    id >= 0 && (wide || mobile) ? height + (mobile ? 0 : narrow ? 12 : 18) : 0;
  const padding = {
    left:
      side +
      (id >= 0 && !wide && !mobile
        ? (narrow ? 12 : 18) + (w <= 1120 ? 303 : 337)
        : 0),
    right: 0,
    bottom,
    top: Math.max(
      0,
      Math.min(
        (narrow ? 120 : 77) + (wide ? (mobile ? 68 : 54) : 0),
        h - bottom - 10,
      ),
    ),
  };
  const ids = places
    .map((_, i) => i)
    .filter((i) =>
      ("서울 " + district(i) + " " + places[i][0]).includes(query.trim()),
    );
  const values = data.map((a) => format(a[m][q + 7], m));
  function pick(i: number) {
    list(false);
    notify("");
    if (i < 0) {
      update({ area: "none", detail: 0, compare: 0 });
      return;
    }
    const [, lng, lat] = places[i];
    update({
      area: i,
      lng,
      lat,
      zoom: Math.max(camera.zoom, 12.9),
      compare: 0,
    });
  }
  function metric(k: number) {
    update({ metric: k, [k >= 2 ? "shop" : "home"]: k % 2 });
  }
  function toggle(i: number) {
    if (!saved.includes(i) && saved.length === 3) {
      notify(
        "최대 세 곳까지 비교할 수 있습니다. 비교함에서 한 곳을 빼 주세요.",
      );
      return;
    }
    notify("");
    update({
      saved: (saved.includes(i)
        ? saved.filter((n) => n !== i)
        : [...saved, i]
      ).join(","),
    });
  }
  useEffect(() => {
    const sync = () =>
      viewport({ w: window.innerWidth, h: window.innerHeight });
    sync();
    window.addEventListener("resize", sync);
    return () => window.removeEventListener("resize", sync);
  }, []);
  useEffect(() => {
    if (listing) search.current?.focus();
  }, [listing]);
  useEffect(() => {
    if (!message) return;
    const t = setTimeout(() => notify(""), 3500);
    return () => clearTimeout(t);
  }, [message]);
  useEffect(() => {
    function escape(e: KeyboardEvent) {
      if (e.key !== "Escape") return;
      if (listing) list(false);
      else if (compare) update({ compare: 0 });
      else if (wide) update({ detail: 0 });
      else update({ area: "none" });
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [listing, compare, wide]);
  if (!w)
    return <main className="atlas">성수동 지도를 준비하고 있습니다…</main>;
  return (
    <main
      className={[
        "atlas",
        folded && !narrow ? "folded" : "",
        listing && narrow ? "listing" : "",
        m >= 2 ? "shop" : "",
        dragging ? "resizing" : "",
      ].join(" ")}
    >
      <CityMap
        padding={padding}
        camera={camera}
        dragging={dragging}
        selected={id}
        pick={pick}
        values={values}
        saveCamera={(c) =>
          update({ lng: c.longitude, lat: c.latitude, zoom: c.zoom })
        }
        reset={() =>
          update({
            lng: station.longitude,
            lat: station.latitude,
            zoom: viewCamera(new URLSearchParams(), w).zoom,
          })
        }
      />
      {listing && narrow && (
        <div className="veil" onClick={() => list(false)} />
      )}
      <button
        className="restore float"
        aria-label="사이드바 열기"
        onClick={() => fold(false)}
      >
        <Icon name="menu" />
      </button>
      <aside inert={narrow ? !listing : folded}>
        <header>
          <h1>
            <Logo />
          </h1>
          <button
            className="sideSwitch"
            aria-label="사이드바 숨기기"
            onClick={() => fold(true)}
          >
            <Icon name="fold" />
          </button>
          <button
            className="mobile end"
            aria-label="목록 닫기"
            onClick={() => list(false)}
          >
            <Icon name="close" />
          </button>
        </header>
        <label className="search">
          <Icon name="search" />
          <input
            type="search"
            placeholder="구 또는 동 이름 검색"
            aria-label="지역 검색"
            ref={search}
            maxLength={80}
            value={query}
            onChange={(e) => update({ q: e.target.value })}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing && ids.length)
                pick(ids[0]);
            }}
          />
        </label>
        <div className="title between">
          <b>지역 탐색</b>
          <span>{ids.length}곳</span>
        </div>
        <div className="head between">
          <span>행정동</span>
          {sample && (
            <>
              <span>8분기 추이</span>
              <span>{m === 1 ? "㎡당 가격" : labels[m]}</span>
            </>
          )}
        </div>
        <div className="list">
          {ids.map((i) => (
            <button
              className={"item " + (id === i ? "selected" : "")}
              aria-pressed={i === id}
              key={i}
              onClick={() => pick(i)}
            >
              <span>
                {places[i][0]}
                <small>서울 {district(i)}</small>
              </span>
              {sample && (
                <>
                  <Chart mini k={m} q={q} values={series(data, i, m, q)} />
                  <b>{values[i]}</b>
                </>
              )}
            </button>
          ))}
          {!ids.length && (
            <p className="empty">
              일치하는 지역이 없습니다. 성수 또는 송정동을 검색해 보세요.
            </p>
          )}
        </div>
        <div className="foot">
          주민센터 기준 위치 ·{" "}
          {sample ? "분석 수치는 예시입니다." : "관측 자료 공개 준비 중입니다."}
        </div>
      </aside>
      {sample && (
        <nav className="float" aria-label="지도 필터">
          {["아파트", "상권"].map((name, i) => (
            <button
              key={name}
              aria-pressed={Math.floor(m / 2) === i}
              className={Math.floor(m / 2) === i ? "selected" : ""}
              onClick={() => metric(axes[i])}
            >
              <Icon name={i ? "shop" : "home"} />
              {name}
            </button>
          ))}
          <label>
            <select
              aria-label="지도 지표"
              value={m}
              onChange={(e) => metric(+e.target.value)}
            >
              <MetricOptions business={m >= 2} />
            </select>
          </label>
          <label>
            <select
              aria-label="기준 분기"
              value={q}
              onChange={(e) => update({ quarter: +e.target.value })}
            >
              {[3, 2, 1, 0].map((t) => (
                <option value={t} key={t}>
                  {period(t)}
                </option>
              ))}
            </select>
          </label>
        </nav>
      )}
      <div className="tool float">
        <b className="mobile logo">
          <Logo />
        </b>
        <button
          className="mobile"
          aria-label="지역 검색과 목록"
          onClick={() => list(true)}
        >
          <Icon name="search" />
        </button>
        {sample ? (
          <>
            <span className="demo">예시 데이터</span>
            <button
              aria-label="비교함"
              aria-expanded={compare}
              onClick={() => update({ compare: +!compare }, !compare)}
            >
              <Icon name="compare" />
              <span className="txt">비교함</span>
              <b>{saved.length}</b>
            </button>
          </>
        ) : (
          <small>관측 자료 준비 중</small>
        )}
      </div>
      {sample && (narrow || folded) && (
        <div className="note">주민센터 기준 · 가상 수치</div>
      )}
      {id >= 0 && (
        <AnalysisPanel
          {...{ id, data, wide, axes, q, mobile, min, max, height, drag }}
          metric={m}
          saved={saved.includes(id)}
          resize={(size) =>
            setHeights((old) => {
              const next = old.slice();
              next[+wide] = Math.min(max, Math.max(min, size));
              return next;
            })
          }
          toggle={() => toggle(id)}
          setMetric={metric}
          setAxis={(k) =>
            Math.floor(k / 2) === Math.floor(m / 2)
              ? metric(k)
              : update({ [k >= 2 ? "shop" : "home"]: k % 2 })
          }
          expand={() => update({ detail: +!wide }, !wide)}
          close={() => pick(-1)}
        />
      )}
      {message && (
        <div className="msg" role="alert">
          {message}
        </div>
      )}
      {sample && compare && (
        <section className="compare float" aria-label="지역 비교">
          <div className="between">
            <h2>지역 비교</h2>
            <button
              className="icon"
              aria-label="비교 닫기"
              onClick={() => update({ compare: 0 })}
            >
              <Icon name="close" />
            </button>
          </div>
          <p className="muted">
            {saved.length < 2
              ? "비교 담기로 두 곳 이상 선택하세요."
              : period(q) + " 기준 · 최대 세 곳"}
          </p>
          {saved.length > 0 &&
            [-1, 0, 1, 2, 3].map((k) => (
              <div
                className="grid"
                key={k}
                style={{ "--n": saved.length } as CSSProperties}
              >
                <span>
                  {k < 0 ? "행정동" : (k >= 2 ? "커피·음료 " : "") + labels[k]}
                </span>
                {saved.map((i) =>
                  k < 0 ? (
                    <button
                      onClick={() => toggle(i)}
                      key={i}
                      aria-label={places[i][0] + " 비교 제거"}
                    >
                      {places[i][0]} ×
                    </button>
                  ) : (
                    <b key={i}>{format(data[i][k][q + 7], k)}</b>
                  ),
                )}
              </div>
            ))}
        </section>
      )}
    </main>
  );
}
