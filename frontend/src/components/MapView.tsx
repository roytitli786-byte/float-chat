import { useEffect, useState } from "react";
import {
  CircleMarker,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";
import type { MapData, MapMarker } from "../lib/api/types";

const TRAJECTORY_COLORS = ["#356b7b", "#bd654f", "#8b704b", "#315963", "#a05b46"];

function FitMapBounds({ data }: { data: MapData }) {
  const map = useMap();

  useEffect(() => {
    if (!data.markers.length) return;
    if (data.markers.length === 1) {
      const marker = data.markers[0];
      map.setView([marker.lat, marker.lon], Math.max(data.zoom, 6));
      return;
    }
    map.fitBounds(
      data.markers.map((marker) => [marker.lat, marker.lon]),
      { padding: [24, 24], maxZoom: 7 },
    );
  }, [data, map]);

  return null;
}

function MarkerPopup({ marker }: { marker: MapMarker }) {
  return (
    <dl className="map-popup">
      <div><dt>WMO</dt><dd>{marker.wmo_id ?? "Unknown"}</dd></div>
      <div><dt>Profile</dt><dd>{marker.profile_id}</dd></div>
      <div><dt>Cycle</dt><dd>{marker.cycle_number ?? "—"}</dd></div>
      <div><dt>Timestamp</dt><dd>{marker.timestamp ?? "—"}</dd></div>
      <div><dt>Position</dt><dd>{marker.lat.toFixed(3)}°, {marker.lon.toFixed(3)}°</dd></div>
      {marker.surface_temp_c !== null && (
        <div><dt>Surface temperature</dt><dd>{marker.surface_temp_c} °C</dd></div>
      )}
      {marker.surface_psal_psu !== null && (
        <div><dt>Surface salinity</dt><dd>{marker.surface_psal_psu} PSU</dd></div>
      )}
    </dl>
  );
}

export default function MapView({ mapData }: { mapData: MapData }) {
  const [tileError, setTileError] = useState(false);
  const trajectoryColors = new Map(
    mapData.trajectories.map((trajectory, index) => [
      trajectory.wmo_id,
      TRAJECTORY_COLORS[index % TRAJECTORY_COLORS.length],
    ]),
  );

  return (
    <section className="map-view" aria-labelledby="map-view-title">
      <div className="view-heading">
        <div>
          <h3 id="map-view-title">Float locations</h3>
          <p>{mapData.markers.length} profiles · {mapData.trajectories.length} drift trajectories</p>
        </div>
        <span className="map-note">OSM basemap needs network access · approximate positions only</span>
      </div>
      <div className="leaflet-frame">
        <MapContainer
          center={mapData.center}
          zoom={mapData.zoom}
          scrollWheelZoom={false}
          className="leaflet-map"
          aria-label="Map of ARGO float observations"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            eventHandlers={{
              tileerror: () => setTileError(true),
              tileload: () => setTileError(false),
            }}
          />
          <FitMapBounds data={mapData} />
          {mapData.trajectories.map((trajectory) => (
            <Polyline
              key={`trajectory-${trajectory.wmo_id}`}
              positions={trajectory.coordinates}
              pathOptions={{
                color: trajectoryColors.get(trajectory.wmo_id) ?? "#356b7b",
                weight: 2,
                opacity: 0.75,
              }}
            />
          ))}
          {mapData.markers.map((marker) => (
            <CircleMarker
              key={marker.profile_id}
              center={[marker.lat, marker.lon]}
              radius={6}
              pathOptions={{ color: "#ffffff", weight: 2, fillColor: "#bd654f", fillOpacity: 0.95 }}
            >
              <Popup><MarkerPopup marker={marker} /></Popup>
            </CircleMarker>
          ))}
        </MapContainer>
      </div>
      {tileError && (
        <p className="map-tile-warning" role="status">
          Map tiles are unavailable right now. Float coordinates remain visible on the map.
        </p>
      )}
      <div className="map-legend" aria-label="Map legend">
        <span><i className="legend-dot" />Profile location</span>
        <span><i className="legend-line" />Float trajectory</span>
        <span>Use the map controls to zoom and explore.</span>
      </div>
    </section>
  );
}
