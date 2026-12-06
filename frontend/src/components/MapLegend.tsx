import {
  ELEVATION_BANDS,
  REGION_META,
  REGION_ORDER,
} from '../data/turkeyProvincesSvg';
import type { MapLayer } from '../types';

export function MapLegend({ layer }: { layer: MapLayer }) {
  if (layer === 'physical') {
    return (
      <div className="map-legend" aria-label="Yükselti lejantı">
        <span className="map-legend__title">Yükselti</span>
        <div className="map-legend__scale">
          {ELEVATION_BANDS.map((band) => (
            <span key={band.label} className="map-legend__band">
              <span className="map-legend__swatch" style={{ background: band.color }} />
              <span>{band.label}</span>
            </span>
          ))}
        </div>
        <p className="map-legend__note">Koyu tonlar yükseldikçe artar; kıyı ovaları açık yeşildir.</p>
      </div>
    );
  }

  if (layer === 'blank') {
    return (
      <div className="map-legend map-legend--blank" aria-label="Dilsiz harita lejantı">
        <span className="map-legend__title">Dilsiz harita</span>
        <p>
          Yalnızca il sınırları görünür. Adları açmak için başka bir katmana geç veya
          yakınlaştırarak ipuçlarını kullan.
        </p>
      </div>
    );
  }

  return (
    <div className="map-legend" aria-label="Bölge lejantı">
      <span className="map-legend__title">Coğrafi bölgeler</span>
      <div className="map-legend__regions">
        {REGION_ORDER.map((key) => (
          <span key={key} className="map-legend__region">
            <span className="map-legend__dot" style={{ background: REGION_META[key].color }} />
            {REGION_META[key].name}
          </span>
        ))}
      </div>
    </div>
  );
}
