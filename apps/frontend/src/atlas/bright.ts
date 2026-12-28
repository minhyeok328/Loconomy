import type { StyleSpecification } from "maplibre-gl";

export const brightUrl = "https://tiles.openfreemap.org/styles/bright";

// Retain Bright's sources, sprites and geometry filters. Only change presentation.
export function customizeBright(style: StyleSpecification) {
  for (const layer of style.layers) {
    const id = layer.id;
    if (layer.type === "background")
      layer.paint = { ...layer.paint, "background-color": "#f1f6f6" };
    if (layer.type === "fill") {
      const color = /water/.test(id)
        ? "#9ed7eb"
        : /park|wood|grass|cemetery/.test(id)
          ? "#b8e2cf"
          : /building/.test(id)
            ? "#dce6e8"
            : /landuse/.test(id)
              ? "#ebf1f2"
              : null;
      if (color) {
        layer.paint = { ...layer.paint, "fill-color": color };
        delete layer.paint["fill-pattern"];
        if (id.includes("building")) {
          layer.minzoom = 12;
          layer.paint["fill-outline-color"] = color;
          layer.paint["fill-opacity"] = [
            "interpolate",
            ["linear"],
            ["zoom"],
            12,
            0,
            14,
            0.8,
            16,
            1,
          ];
        }
      }
    }
    if (layer.type === "line") {
      const paint = (layer.paint ??= {});
      if (id.startsWith("waterway")) paint["line-color"] = "#9ed7eb";
      else if (id.includes("railway")) {
        paint["line-color"] = "#6bb69e";
        paint["line-opacity"] = 0.87;
        if (id.includes("hatch"))
          layer.layout = { ...layer.layout, visibility: "none" };
        if (id === "railway-transit")
          paint["line-width"] = [
            "interpolate",
            ["linear"],
            ["zoom"],
            11,
            1,
            14,
            1.8,
            17,
            3.2,
          ];
      } else if (/^(bridge|tunnel|highway)[_-]/.test(id)) {
        const major = /primary|trunk|motorway|major/.test(id);
        paint["line-color"] = /casing|subtle/.test(id)
          ? major
            ? "#ddd5ba"
            : "#d7e0e1"
          : major
            ? "#f9efd6"
            : "#ffffff";
        if (id.includes("path")) layer.minzoom = 16;
      }
      if (id.includes("boundary")) paint["line-opacity"] = 0.32;
    }
    if (layer.type !== "symbol") continue;
    const layout = (layer.layout ??= {}),
      paint = (layer.paint ??= {});
    const field = layout["text-field"];
    if (field && JSON.stringify(field).includes("name:nonlatin"))
      layout["text-field"] = [
        "coalesce",
        ["get", "name:ko"],
        ["get", "name"],
        ["get", "name_en"],
      ];
    if (/oneway|shield|highway-name-path/.test(id))
      layer.minzoom = Math.max(layer.minzoom ?? 0, 17);
    if (id.startsWith("poi_r"))
      layer.minzoom = Math.max(layer.minzoom ?? 0, 16);
    if (id === "poi_transit")
      layer.filter = [
        "any",
        ["in", ["get", "class"], ["literal", ["rail", "railway", "airport"]]],
        [">=", ["zoom"], 16],
      ];
    if (id === "highway-name-minor") layer.minzoom = 15;
    if (field && !id.includes("shield")) {
      paint["text-color"] = id.startsWith("water") ? "#286c89" : "#40596a";
      paint["text-halo-color"] = "#ffffff";
      paint["text-halo-width"] = 1.5;
      layout["text-font"] = ["Noto Sans Regular"];
      if (id.startsWith("highway-name")) layout["text-size"] = 12;
    }
  }
  return style;
}
