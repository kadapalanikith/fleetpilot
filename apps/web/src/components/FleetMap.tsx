"use client";

import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

export interface MapMarkerItem {
  id: string;
  label: string;
  sublabel?: string;
  latitude: number;
  longitude: number;
  color: string;
  selected?: boolean;
}

interface FleetMapProps {
  markers: MapMarkerItem[];
  routePath?: [number, number][]; // [lon, lat] pairs
  onSelectMarker?: (id: string) => void;
  heightClass?: string;
}

const OSM_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "&copy; OpenStreetMap contributors",
    },
  },
  layers: [
    {
      id: "osm-tiles",
      type: "raster",
      source: "osm",
      minzoom: 0,
      maxzoom: 19,
    },
  ],
};

export function FleetMap({
  markers,
  routePath,
  onSelectMarker,
  heightClass = "h-[520px]",
}: FleetMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerObjsRef = useRef<maplibregl.Marker[]>([]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: OSM_STYLE,
      center: [-98.5795, 39.8283],
      zoom: 3.5,
    });
    map.addControl(new maplibregl.NavigationControl(), "top-right");
    mapRef.current = map;

    return () => {
      markerObjsRef.current.forEach((m) => m.remove());
      markerObjsRef.current = [];
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markerObjsRef.current.forEach((m) => m.remove());
    markerObjsRef.current = [];

    const bounds = new maplibregl.LngLatBounds();
    markers.forEach((item) => {
      const el = document.createElement("button");
      el.type = "button";
      el.title = item.label;
      el.style.width = item.selected ? "18px" : "14px";
      el.style.height = item.selected ? "18px" : "14px";
      el.style.borderRadius = "9999px";
      el.style.backgroundColor = item.color;
      el.style.border = item.selected ? "3px solid #0f172a" : "2px solid #ffffff";
      el.style.boxShadow = "0 1px 4px rgba(0,0,0,0.35)";
      el.style.cursor = "pointer";
      if (onSelectMarker) {
        el.addEventListener("click", () => onSelectMarker(item.id));
      }

      const popup = new maplibregl.Popup({ offset: 14 }).setText(
        item.sublabel ? `${item.label} — ${item.sublabel}` : item.label
      );

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([item.longitude, item.latitude])
        .setPopup(popup)
        .addTo(map);
      markerObjsRef.current.push(marker);
      bounds.extend([item.longitude, item.latitude]);
    });

    if (routePath && routePath.length >= 2) {
      routePath.forEach((pt) => bounds.extend(pt));
      const applyRoute = () => {
        const data: GeoJSON.Feature<GeoJSON.LineString> = {
          type: "Feature",
          properties: {},
          geometry: { type: "LineString", coordinates: routePath },
        };
        const existing = map.getSource("route-line") as maplibregl.GeoJSONSource | undefined;
        if (existing) {
          existing.setData(data);
        } else {
          map.addSource("route-line", { type: "geojson", data });
          map.addLayer({
            id: "route-line-layer",
            type: "line",
            source: "route-line",
            paint: { "line-color": "#1d4ed8", "line-width": 4 },
          });
        }
      };
      if (map.isStyleLoaded()) applyRoute();
      else map.once("load", applyRoute);
    }

    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, { padding: 60, maxZoom: 14, duration: 500 });
    }
  }, [markers, routePath, onSelectMarker]);

  return (
    <div
      ref={containerRef}
      className={`w-full ${heightClass} rounded-lg border border-slate-200 overflow-hidden bg-slate-100`}
    />
  );
}
