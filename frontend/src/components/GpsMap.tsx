import "leaflet/dist/leaflet.css";
import type { LatLngTuple } from "leaflet";
import { useEffect, useMemo } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";
import { nearestIndex } from "../lib";
import type { GpsSeries } from "../types";

function FitBounds({ points }: { points: LatLngTuple[] }) {
  const map = useMap();
  useEffect(() => {
    if (points.length > 0) map.fitBounds(points, { padding: [24, 24], maxZoom: 18 });
  }, [map, points]);
  return null;
}

export default function GpsMap({ gps, cursorT }: { gps: GpsSeries; cursorT: number | null }) {
  const { points, times } = useMemo(() => {
    const pts: LatLngTuple[] = [];
    const ts: number[] = [];
    gps.t_s.forEach((t, i) => {
      const lat = gps.lat[i];
      const lon = gps.lon[i];
      if (lat !== null && lon !== null) {
        pts.push([lat, lon]);
        ts.push(t);
      }
    });
    return { points: pts, times: ts };
  }, [gps]);

  if (!gps.available || points.length === 0) {
    return (
      <section>
        <h2>GPS track</h2>
        <p className="note">GPS: not in this log.</p>
      </section>
    );
  }

  const cursorIdx = cursorT === null ? -1 : nearestIndex(times, cursorT);
  return (
    <section>
      <h2>GPS track</h2>
      <MapContainer center={points[0]} zoom={16} className="map" scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitBounds points={points} />
        <Polyline positions={points} pathOptions={{ color: "#2563eb", weight: 3 }} />
        <CircleMarker center={points[0]} radius={7} pathOptions={{ color: "#18181b", fillColor: "#fff", fillOpacity: 1 }}>
          <Tooltip>Start</Tooltip>
        </CircleMarker>
        <CircleMarker
          center={points[points.length - 1]}
          radius={7}
          pathOptions={{ color: "#18181b", fillColor: "#18181b", fillOpacity: 1 }}
        >
          <Tooltip>End</Tooltip>
        </CircleMarker>
        {cursorIdx >= 0 && (
          <CircleMarker
            center={points[cursorIdx]}
            radius={9}
            pathOptions={{ color: "#fff", weight: 2, fillColor: "#2563eb", fillOpacity: 1 }}
          />
        )}
      </MapContainer>
    </section>
  );
}
