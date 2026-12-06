import {
  MAP_VIEWBOX,
  PROVINCE_BY_PLATE,
  REGION_META,
  TURKEY_PROVINCES,
} from '../data/turkeyProvincesSvg';

const HIGHLIGHTS = [34, 6, 35, 27, 65, 61, 25, 42];

export function MiniTurkeyMap({ className = '' }: { className?: string }) {
  return (
    <svg
      className={`mini-map ${className}`.trim()}
      viewBox={`0 0 ${MAP_VIEWBOX.width} ${MAP_VIEWBOX.height}`}
      role="img"
      aria-label="Türkiye'nin yedi coğrafi bölgesini gösteren renkli harita"
    >
      <defs>
        <linearGradient id="mini-map-sea" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#dceef2" />
          <stop offset="100%" stopColor="#eef5f1" />
        </linearGradient>
        <filter id="mini-map-soft" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="2" stdDeviation="2" floodColor="#17324d" floodOpacity="0.13" />
        </filter>
      </defs>
      <rect width={MAP_VIEWBOX.width} height={MAP_VIEWBOX.height} rx="28" fill="url(#mini-map-sea)" />
      <g filter="url(#mini-map-soft)">
        {TURKEY_PROVINCES.map((province) => (
          <path
            key={province.plateCode}
            d={province.path}
            fill={REGION_META[province.region].color}
            fillOpacity={0.86}
            stroke="#fffaf0"
            strokeWidth={0.8}
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </g>
      {HIGHLIGHTS.map((plate, index) => {
        const province = PROVINCE_BY_PLATE.get(plate);
        if (!province) return null;
        return (
          <g
            key={plate}
            className="mini-map__pin"
            style={{ animationDelay: `${index * 0.22}s` }}
            transform={`translate(${province.labelX} ${province.labelY})`}
          >
            <circle r="9" fill="#fffaf0" opacity="0.95" />
            <circle r="4.5" fill="#17324d" />
          </g>
        );
      })}
      <g className="mini-map__route" fill="none" stroke="#17324d" strokeWidth="2" strokeDasharray="5 9" opacity="0.35">
        <path d="M207 174 Q 350 90 486 277" />
        <path d="M486 277 Q 640 350 933 303" />
        <path d="M207 174 Q 450 410 933 303" />
      </g>
    </svg>
  );
}
