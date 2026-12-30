import { PMTiles } from "../vendor/cadastre/pmtiles.mjs";
import { VectorTile } from "../vendor/cadastre/vector-tile.mjs";
import Pbf from "../vendor/cadastre/pbf.mjs";

const archive = new PMTiles("https://pub-f9d4d8c3e04d4318832ab39d095575b6.r2.dev/APSAC_AP_Cadastrals.pmtiles");
const zoom = 13;

// Even-odd containment handles polygon holes and multipart survey parcels.
function contains(rings, x, y) {
  let inside = false;
  for (const ring of rings) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const a = ring[i], b = ring[j];
      if ((a.y > y) !== (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) inside = !inside;
    }
  }
  return inside;
}

export async function surveyAt(lat, lng, signal) {
  const scale = 2 ** zoom;
  const tx = (lng + 180) / 360 * scale;
  const ty = (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * scale;
  const x = Math.floor(tx), y = Math.floor(ty);
  const tile = await archive.getZxy(zoom, x, y, signal);
  if (!tile) return [];
  const layer = new VectorTile(new Pbf(new Uint8Array(tile.data))).layers.APSAC_AP_Cadastrals;
  const matches = [];
  for (let i = 0; layer && i < layer.length; i++) {
    const f = layer.feature(i);
    if (f.type !== 3 || !f.properties.parcel_num) continue;
    const px = (tx-x)*f.extent, py = (ty-y)*f.extent;
    const [left, top, right, bottom] = f.bbox();
    if (px < left || px > right || py < top || py > bottom || !contains(f.loadGeometry(), px, py)) continue;
    matches.push(f.toGeoJSON(x,y,zoom));
  }
  return matches;
}

// Read the same cadastral tiles used for point selection, narrowed by the village index.
export async function surveyByNumber(tiles, survey, sameLocality, signal) {
  const found = new Map();
  for (let start = 0; start < tiles.length; start += 6) {
    await Promise.all(tiles.slice(start, start + 6).map(async ([x,y]) => {
      const tile = await archive.getZxy(zoom, x, y, signal);
      if (!tile) return;
      const layer = new VectorTile(new Pbf(new Uint8Array(tile.data))).layers.APSAC_AP_Cadastrals;
      for (let i = 0; layer && i < layer.length; i++) {
        const f = layer.feature(i), p = f.properties;
        if (f.type !== 3 || String(p.parcel_num).trim().toUpperCase() !== survey.toUpperCase() || !sameLocality(p)) continue;
        const feature = f.toGeoJSON(x,y,zoom);
        const key = p.objectid ?? f.id;
        const group = key == null ? null : found.get(key);
        const polygons = feature.geometry.type === "Polygon" ? [feature.geometry.coordinates] : feature.geometry.coordinates;
        if (group) group.geometry.coordinates.push(...polygons);
        else found.set(key ?? Symbol(), {...feature, geometry:{type:"MultiPolygon",coordinates:polygons}});
      }
    }));
  }
  return [...found.values()];
}
