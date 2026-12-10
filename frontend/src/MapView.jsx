import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.heat";
import { COLORS, LEVELS, ROUTE_COLORS, fmtTime } from "./risk";

const HEAT_GRADIENT = { 0.3: "#e2c400", 0.55: "#f08a00", 0.8: "#d62828", 1: "#6a040f" };

function popup(cp) {
  return `<b>Mile ${cp.mile}</b> · ${cp.label}<br>${fmtTime(cp.eta)}<br>
    Wind ${cp.wind_mph} mph · Rain ${cp.rain_in_hr} in/hr · Snow ${cp.snow_in_hr} in/hr`;
}

export default function MapView({ result, selected, onSelect, hour, showHeat }) {
  const elRef = useRef(null);
  const mapRef = useRef(null);
  const routeLayer = useRef(null);
  const pointLayer = useRef(null);
  const heatLayer = useRef(null);

  useEffect(() => {
    const map = L.map(elRef.current, { preferCanvas: true }).setView([39.5, -98.35], 4);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);
    routeLayer.current = L.layerGroup().addTo(map);
    pointLayer.current = L.layerGroup().addTo(map);
    heatLayer.current = L.heatLayer([], { radius: 38, blur: 30, max: 1, minOpacity: 0.35, gradient: HEAT_GRADIENT });
    mapRef.current = map;
    return () => map.remove();
  }, []);

  useEffect(() => {
    if (!result) return;
    const pts = result.routes.flatMap((r) => r.coords);
    mapRef.current.fitBounds(L.latLngBounds(pts), { padding: [40, 40] });
  }, [result]);

  useEffect(() => {
    routeLayer.current.clearLayers();
    if (!result) return;
    const order = result.routes.map((_, i) => i).sort((a, b) => (a === selected) - (b === selected));
    order.forEach((i) => {
      const r = result.routes[i];
      const active = i === selected;
      L.polyline(r.coords, {
        color: ROUTE_COLORS[i % ROUTE_COLORS.length],
        weight: active ? 7 : 4,
        opacity: active ? 0.95 : 0.55,
        dashArray: active ? null : "8 8",
      })
        .bindTooltip(`${r.label}${r.recommended ? " ★ recommended" : ""}`, { sticky: true })
        .on("click", () => onSelect(i))
        .addTo(routeLayer.current);
    });
  }, [result, selected, onSelect]);

  useEffect(() => {
    pointLayer.current.clearLayers();
    if (!result) return;
    const { origin, destination } = result;
    [origin, destination].forEach((p, i) =>
      L.circleMarker([p.lat, p.lon], { radius: 9, color: "#111", weight: 3, fillColor: i ? "#111" : "#fff", fillOpacity: 1 })
        .bindTooltip(i ? "Destination" : "Origin")
        .addTo(pointLayer.current)
    );
    result.routes[selected].checkpoints.forEach((cp) =>
      L.circleMarker([cp.lat, cp.lon], {
        radius: 6,
        color: "#fff",
        weight: 1.5,
        fillColor: COLORS[cp.level],
        fillOpacity: 1,
      })
        .bindPopup(popup(cp))
        .addTo(pointLayer.current)
    );
  }, [result, selected]);

  useEffect(() => {
    const layer = heatLayer.current;
    const map = mapRef.current;
    if (!result || !showHeat) {
      if (map.hasLayer(layer)) map.removeLayer(layer);
      return;
    }
    const pts = [];
    for (const p of result.heat) {
      const lvl = p.levels[hour];
      if (lvl > 0) pts.push([p.lat, p.lon, (lvl + 1) / 5]);
    }
    layer.setLatLngs(pts);
    if (!map.hasLayer(layer)) layer.addTo(map);
  }, [result, hour, showHeat]);

  return <div ref={elRef} className="map" />;
}
