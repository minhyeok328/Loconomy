"use client";
import { useEffect, useState, useRef } from "react";
import Map, { Marker, type MapRef } from "react-map-gl/maplibre";
import type { StyleSpecification } from "maplibre-gl";
import { station, places } from "./seongsu";
import { customizeBright, brightUrl } from "./bright";
import { Icon } from "./icon";

type Camera = typeof station & { zoom: number };
type Props = {
  camera: Camera;
  padding: { top: number; left: number; bottom: number; right: number };
  selected: number;
  values: string[];
  pick: (i: number) => void;
  saveCamera: (camera: Camera) => void;
  reset: () => void;
  dragging: boolean;
};
const empty: StyleSpecification = { version: 8, sources: {}, layers: [] };

export default function CityMap({
  camera,
  padding,
  selected,
  values,
  pick,
  saveCamera,
  reset,
  dragging,
}: Props) {
  const ref = useRef<MapRef>(null);
  const [style, setStyle] = useState<StyleSpecification>();
  const [error, setError] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [zoom, setZoom] = useState(camera.zoom);
  const { longitude, latitude, zoom: level } = camera;
  const { left, top, bottom } = padding;
  useEffect(() => {
    const abort = new AbortController();
    const timeout = setTimeout(() => setError(true), 17000);
    fetch(brightUrl, { signal: abort.signal })
      .then(async (response) => {
        if (!response.ok) throw Error("Bright");
        const bright: StyleSpecification = await response.json();
        if (!abort.signal.aborted) setStyle(customizeBright(bright));
      })
      .catch(() => {
        if (!abort.signal.aborted) setError(true);
      });
    return () => {
      clearTimeout(timeout);
      abort.abort();
    };
  }, []);
  useEffect(() => {
    const map = ref.current;
    if (!map) return;
    const center = map.getCenter();
    const changed =
      Math.abs(center.lng - longitude) + Math.abs(center.lat - latitude) >
        0.000001 || Math.abs(level - map.getZoom()) > 0.0001;
    const previous = map.getPadding();
    if (
      changed ||
      previous.left !== left ||
      previous.top !== top ||
      previous.bottom !== bottom
    )
      map.easeTo({
        center: [longitude, latitude],
        zoom: level,
        padding: { left, top, bottom, right: 0 },
        duration: dragging ? 0 : 520,
        essential: true,
      });
  }, [longitude, latitude, level, left, top, bottom, dragging]);
  const chosen = places[selected];
  return (
    <>
      <div id="map">
        <Map
          ref={ref}
          initialViewState={{ ...camera, padding }}
          mapStyle={style ?? empty}
          minZoom={9}
          maxZoom={19}
          attributionControl={false}
          dragRotate={false}
          touchPitch={false}
          renderWorldCopies={false}
          localIdeographFontFamily="Malgun Gothic, Apple SD Gothic Neo, sans-serif"
          onLoad={(event) => event.target.touchZoomRotate.disableRotation()}
          onIdle={(e) => {
            if (
              e.target.getSource("openmaptiles") &&
              e.target.queryRenderedFeatures().length
            )
              setLoaded(true);
          }}
          onMoveEnd={(e) => {
            const { longitude, latitude, zoom } = e.viewState;
            setZoom(zoom);
            if (e.originalEvent || "userZoom" in e)
              saveCamera({ longitude, latitude, zoom });
          }}
        >
          <Marker {...station}>
            <div className="station">
              <b>2</b>성수역
            </div>
          </Marker>
          {places.map(([name, lng, lat], i) => {
            if (
              i !== selected &&
              (zoom < 12.3 ||
                (chosen &&
                  Math.hypot(lng - chosen[1], lat - chosen[2]) *
                    ((512 * 2 ** zoom) / 360) <
                    94))
            )
              return null;
            return (
              <Marker
                key={name}
                longitude={lng}
                latitude={lat}
                anchor="bottom"
                offset={[0, -7]}
              >
                <button
                  className={"pin " + (i === selected ? "chosen" : "")}
                  aria-label={"지도에서 " + name + " 선택"}
                  title="주민센터 기준 위치"
                  onClick={() => pick(i)}
                >
                  {name}
                  {values[i] && <b>{values[i]}</b>}
                </button>
              </Marker>
            );
          })}
        </Map>
      </div>
      <div className="zoom float">
        <button
          aria-label="지도 확대"
          onClick={() =>
            ref.current?.zoomIn({ essential: true }, { userZoom: true })
          }
        >
          ＋
        </button>
        <button
          aria-label="지도 축소"
          onClick={() =>
            ref.current?.zoomOut({ essential: true }, { userZoom: true })
          }
        >
          −
        </button>
        <button aria-label="성수역으로 돌아가기" onClick={reset}>
          <Icon name="target" />
        </button>
      </div>
      <div className="credits" style={{ bottom: bottom + 4 }}>
        <a href="https://openfreemap.org/" target="_blank" rel="noreferrer">
          OpenFreeMap
        </a>{" "}
        ·{" "}
        <a
          href="https://www.openmaptiles.org/"
          target="_blank"
          rel="noreferrer"
        >
          © OpenMapTiles
        </a>{" "}
        ·{" "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
        >
          © OpenStreetMap contributors
        </a>
      </div>
      {error && !loaded && (
        <div role="alert" className="map-error float">
          지도를 불러오지 못했습니다. 네트워크와 WebGL 지원을 확인하세요.{" "}
          <button onClick={() => location.reload()}>다시 시도</button>
        </div>
      )}
    </>
  );
}
