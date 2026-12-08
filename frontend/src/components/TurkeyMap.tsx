import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from 'react';
import {
  MAP_VIEWBOX,
  NEIGHBOUR_LABELS,
  PHYSICAL_LABELS,
  PHYSICAL_WATER,
  PROVINCE_BY_PLATE,
  REGION_META,
  SEA_LABELS,
  TURKEY_PROVINCES,
  elevationColor,
  type RegionKey,
} from '../data/turkeyProvincesSvg';
import type { MapLayer } from '../types';
import { LAYER_META } from '../utils/format';

type PlateStatus = 'correct' | 'wrong' | 'hint';

interface MapView {
  zoom: number;
  x: number;
  y: number;
}

interface TurkeyMapProps {
  layer: MapLayer;
  showLabels: boolean;
  hideBaseLabels?: boolean;
  showRegionAndSeaLabels?: boolean;
  onLayerChange?: (layer: MapLayer) => void;
  onLabelsChange?: (show: boolean) => void;
  onProvinceClick?: (plateCode: number) => void;
  onProvinceDrop?: (plateCode: number, taskId: string) => void;
  statusByPlate?: Record<number, PlateStatus>;
  revealLabels?: Record<number, string>;
  focusPlate?: number | null;
  regionFocus?: RegionKey | null;
  showToolbar?: boolean;
  compact?: boolean;
  className?: string;
}

const MIN_ZOOM = 1;
const MAX_ZOOM = 4.5;
const WIDTH = MAP_VIEWBOX.width;
const HEIGHT = MAP_VIEWBOX.height;

const REGION_LABEL_POSITIONS: Record<RegionKey, { x: number; y: number }> = {
  marmara: { x: 247, y: 168 },
  ege: { x: 148, y: 316 },
  akdeniz: { x: 474, y: 430 },
  ic_anadolu: { x: 516, y: 288 },
  karadeniz: { x: 590, y: 102 },
  dogu_anadolu: { x: 846, y: 224 },
  guneydogu_anadolu: { x: 818, y: 404 },
};

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function clampView(view: MapView): MapView {
  const zoom = clamp(view.zoom, MIN_ZOOM, MAX_ZOOM);
  const minX = WIDTH * (1 - zoom);
  const minY = HEIGHT * (1 - zoom);
  return {
    zoom,
    x: clamp(view.x, minX, 0),
    y: clamp(view.y, minY, 0),
  };
}

function provinceFill(plateCode: number, region: RegionKey, layer: MapLayer, status?: PlateStatus): string {
  if (status === 'correct') return '#3f9b6a';
  if (status === 'wrong') return '#d76b5f';
  if (status === 'hint') return '#e7b44d';
  if (layer === 'region') return REGION_META[region].color;
  if (layer === 'political') return REGION_META[region].soft;
  if (layer === 'physical') {
    const province = PROVINCE_BY_PLATE.get(plateCode);
    return elevationColor(province?.elevation ?? 500);
  }
  return '#f1ecdf';
}

export function TurkeyMap({
  layer,
  showLabels,
  hideBaseLabels = false,
  showRegionAndSeaLabels = false,
  onLayerChange,
  onLabelsChange,
  onProvinceClick,
  onProvinceDrop,
  statusByPlate = {},
  revealLabels = {},
  focusPlate = null,
  regionFocus = null,
  showToolbar = true,
  compact = false,
  className = '',
}: TurkeyMapProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [view, setView] = useState<MapView>({ zoom: 1, x: 0, y: 0 });
  const viewRef = useRef(view);
  const pointersRef = useRef(new Map<number, { x: number; y: number }>());
  const panStartRef = useRef<{ x: number; y: number; view: MapView } | null>(null);
  const pinchRef = useRef<{
    distance: number;
    midpoint: { x: number; y: number };
  } | null>(null);
  const didDragRef = useRef(false);
  const [dragOverPlate, setDragOverPlate] = useState<number | null>(null);

  const applyView = useCallback((next: MapView) => {
    const clamped = clampView(next);
    viewRef.current = clamped;
    setView(clamped);
  }, []);

  const zoomAt = useCallback(
    (factor: number, clientX?: number, clientY?: number) => {
      const svg = svgRef.current;
      if (!svg) return;
      const current = viewRef.current;
      const nextZoom = clamp(current.zoom * factor, MIN_ZOOM, MAX_ZOOM);
      if (Math.abs(nextZoom - current.zoom) < 0.001) return;
      const rect = svg.getBoundingClientRect();
      const pointX =
        clientX === undefined ? WIDTH / 2 : ((clientX - rect.left) / Math.max(1, rect.width)) * WIDTH;
      const pointY =
        clientY === undefined ? HEIGHT / 2 : ((clientY - rect.top) / Math.max(1, rect.height)) * HEIGHT;
      const ratio = nextZoom / current.zoom;
      applyView({
        zoom: nextZoom,
        x: pointX - (pointX - current.x) * ratio,
        y: pointY - (pointY - current.y) * ratio,
      });
    },
    [applyView],
  );

  const resetView = useCallback(() => {
    applyView({ zoom: 1, x: 0, y: 0 });
  }, [applyView]);

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    function handleWheel(event: WheelEvent) {
      event.preventDefault();
      zoomAt(event.deltaY < 0 ? 1.16 : 0.86, event.clientX, event.clientY);
    }
    svg.addEventListener('wheel', handleWheel, { passive: false });
    return () => svg.removeEventListener('wheel', handleWheel);
  }, [zoomAt]);

  useEffect(() => {
    if (focusPlate === null) return;
    const province = PROVINCE_BY_PLATE.get(focusPlate);
    if (!province) return;
    const targetZoom = 2.65;
    applyView({
      zoom: targetZoom,
      x: WIDTH / 2 - targetZoom * province.labelX,
      y: HEIGHT / 2 - targetZoom * province.labelY,
    });
  }, [focusPlate, applyView]);

  useEffect(() => {
    if (layer !== 'blank') return;
    setDragOverPlate(null);
  }, [layer]);

  const handleZoomIn = () => zoomAt(1.24);
  const handleZoomOut = () => zoomAt(1 / 1.24);

  function handlePointerDown(event: ReactPointerEvent<SVGSVGElement>) {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    didDragRef.current = false;
    pointersRef.current.set(event.pointerId, { x: event.clientX, y: event.clientY });

    if (pointersRef.current.size === 2) {
      const [first, second] = Array.from(pointersRef.current.values());
      pinchRef.current = {
        distance: Math.max(1, Math.hypot(second.x - first.x, second.y - first.y)),
        midpoint: { x: (first.x + second.x) / 2, y: (first.y + second.y) / 2 },
      };
      panStartRef.current = null;
    } else if (pointersRef.current.size === 1) {
      panStartRef.current = {
        x: event.clientX,
        y: event.clientY,
        view: { ...viewRef.current },
      };
    }
  }

  function handlePointerMove(event: ReactPointerEvent<SVGSVGElement>) {
    if (!pointersRef.current.has(event.pointerId)) return;
    const svg = svgRef.current;
    if (!svg) return;
    pointersRef.current.set(event.pointerId, { x: event.clientX, y: event.clientY });

    if (pointersRef.current.size >= 2) {
      const [first, second] = Array.from(pointersRef.current.values());
      const distance = Math.max(1, Math.hypot(second.x - first.x, second.y - first.y));
      const midpoint = { x: (first.x + second.x) / 2, y: (first.y + second.y) / 2 };
      const previous = pinchRef.current;
      if (!previous) {
        pinchRef.current = { distance, midpoint };
        return;
      }
      const current = viewRef.current;
      const rect = svg.getBoundingClientRect();
      const factor = distance / previous.distance;
      const nextZoom = clamp(current.zoom * factor, MIN_ZOOM, MAX_ZOOM);
      const pointX = ((midpoint.x - rect.left) / Math.max(1, rect.width)) * WIDTH;
      const pointY = ((midpoint.y - rect.top) / Math.max(1, rect.height)) * HEIGHT;
      const ratio = nextZoom / current.zoom;
      const shiftX = ((midpoint.x - previous.midpoint.x) / Math.max(1, rect.width)) * WIDTH;
      const shiftY = ((midpoint.y - previous.midpoint.y) / Math.max(1, rect.height)) * HEIGHT;
      applyView({
        zoom: nextZoom,
        x: pointX - (pointX - current.x) * ratio + shiftX,
        y: pointY - (pointY - current.y) * ratio + shiftY,
      });
      pinchRef.current = { distance, midpoint };
      didDragRef.current = true;
      return;
    }

    const start = panStartRef.current;
    if (!start) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    if (!didDragRef.current && Math.hypot(dx, dy) < 4) return;
    didDragRef.current = true;
    if (!svg.hasPointerCapture(event.pointerId)) {
      svg.setPointerCapture(event.pointerId);
    }
    const rect = svg.getBoundingClientRect();
    const mapDx = (dx / Math.max(1, rect.width)) * WIDTH;
    const mapDy = (dy / Math.max(1, rect.height)) * HEIGHT;
    applyView({
      zoom: start.view.zoom,
      x: start.view.x + mapDx,
      y: start.view.y + mapDy,
    });
  }

  function releasePointer(event: ReactPointerEvent<SVGSVGElement>) {
    pointersRef.current.delete(event.pointerId);
    if (pointersRef.current.size < 2) pinchRef.current = null;
    if (pointersRef.current.size === 0) panStartRef.current = null;
    if (didDragRef.current) {
      window.setTimeout(() => {
        didDragRef.current = false;
      }, 0);
    }
  }

  function handleProvinceClick(plateCode: number) {
    if (didDragRef.current) return;
    onProvinceClick?.(plateCode);
  }

  function handleDrop(event: React.DragEvent<SVGPathElement>, plateCode: number) {
    if (!onProvinceDrop) return;
    event.preventDefault();
    event.stopPropagation();
    setDragOverPlate(null);
    const taskId = event.dataTransfer.getData('text/plain');
    if (taskId) onProvinceDrop(plateCode, taskId);
  }

  const visibleLabels = useMemo(() => {
    if (!showLabels || layer === 'blank') return [];
    return TURKEY_PROVINCES.filter((province) => view.zoom >= province.minZoom);
  }, [layer, showLabels, view.zoom]);

  const labelScale = 1 / view.zoom;
  const provinceLabelScale = 1 / Math.sqrt(view.zoom);
  const showProvinceLabels = showLabels && layer !== 'blank';
  const scaleBarWidth = clamp(66 * view.zoom, 74, 150);

  return (
    <div className={`turkey-map${compact ? ' turkey-map--compact' : ''} ${className}`.trim()}>
      {showToolbar ? (
        <div className="map-toolbar">
          {onLayerChange ? (
            <div className="map-toolbar__layers" role="group" aria-label="Harita katmanı">
              {(Object.keys(LAYER_META) as MapLayer[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  className={`chip-button${layer === key ? ' is-active' : ''}`}
                  aria-pressed={layer === key}
                  title={LAYER_META[key].description}
                  onClick={() => onLayerChange(key)}
                >
                  {LAYER_META[key].label}
                </button>
              ))}
            </div>
          ) : null}

          {onLabelsChange ? (
            <button
              type="button"
              className={`icon-button icon-button--labelled${showLabels && layer !== 'blank' ? ' is-active' : ''}`}
              aria-pressed={showLabels && layer !== 'blank'}
              aria-label="İl adlarını göster veya gizle"
              title={
                layer === 'blank'
                  ? 'Dilsiz haritada il adları gizlidir.'
                  : 'İl adlarını göster veya gizle'
              }
              disabled={layer === 'blank'}
              onClick={() => onLabelsChange(!showLabels)}
            >
              <span aria-hidden="true">🏷️</span>
              <span>Adlar</span>
            </button>
          ) : null}
        </div>
      ) : null}

      <div className="map-canvas">
        <svg
          ref={svgRef}
          className={`map-svg map-svg--${layer}`}
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          role="group"
          aria-label="Türkiye il haritası. Yakınlaştırmak için artı ve eksi düğmelerini, gezmek için haritayı sürükle."
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={releasePointer}
          onPointerCancel={releasePointer}
          onPointerLeave={releasePointer}
        >
          <defs>
            <pattern id="blank-hatch" width="8" height="8" patternUnits="userSpaceOnUse">
              <path d="M0 8 8 0" stroke="rgba(23,50,77,0.035)" strokeWidth="1" />
            </pattern>
          </defs>

          <rect
            x="0"
            y="0"
            width={WIDTH}
            height={HEIGHT}
            fill={layer === 'blank' ? 'url(#blank-hatch)' : 'transparent'}
          />

          <g transform={`translate(${view.x} ${view.y}) scale(${view.zoom})`}>
            <g className="map-provinces">
              {TURKEY_PROVINCES.map((province) => {
                const status = statusByPlate[province.plateCode];
                const isRegionDimmed =
                  regionFocus !== null &&
                  regionFocus !== undefined &&
                  province.region !== regionFocus;
                const isDropTarget = dragOverPlate === province.plateCode;
                return (
                  <path
                    key={province.plateCode}
                    d={province.path}
                    fill={provinceFill(province.plateCode, province.region, layer, status)}
                    className={[
                      'province',
                      `province--${province.region}`,
                      status ? `is-${status}` : '',
                      isRegionDimmed ? 'is-dimmed' : '',
                      isDropTarget ? 'is-drop-target' : '',
                      onProvinceClick ? 'is-clickable' : '',
                    ]
                      .filter(Boolean)
                      .join(' ')}
                    vectorEffect="non-scaling-stroke"
                    role={onProvinceClick ? 'button' : undefined}
                    tabIndex={onProvinceClick ? 0 : -1}
                    aria-label={`${province.name}, ${REGION_META[province.region].name} Bölgesi`}
                    onClick={() => handleProvinceClick(province.plateCode)}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        handleProvinceClick(province.plateCode);
                      }
                    }}
                    onDragOver={(event) => {
                      if (!onProvinceDrop) return;
                      event.preventDefault();
                      event.dataTransfer.dropEffect = 'move';
                      if (dragOverPlate !== province.plateCode) {
                        setDragOverPlate(province.plateCode);
                      }
                    }}
                    onDragLeave={() => {
                      if (dragOverPlate === province.plateCode) setDragOverPlate(null);
                    }}
                    onDrop={(event) => handleDrop(event, province.plateCode)}
                  >
                    {!hideBaseLabels && layer !== 'blank' ? <title>{province.name}</title> : null}
                  </path>
                );
              })}
            </g>

            {layer === 'region' && (showRegionAndSeaLabels || (!hideBaseLabels && view.zoom < 1.9))
              ? (Object.keys(REGION_LABEL_POSITIONS) as RegionKey[]).map((key) => {
                  const position = REGION_LABEL_POSITIONS[key];
                  return (
                    <text
                      key={key}
                      x={position.x}
                      y={position.y}
                      className="region-label"
                      textAnchor="middle"
                      transform={`translate(${position.x} ${position.y}) scale(${labelScale}) translate(${-position.x} ${-position.y})`}
                    >
                      {REGION_META[key].name.toLocaleUpperCase('tr-TR')}
                    </text>
                  );
                })
              : null}

            {layer === 'physical'
              ? PHYSICAL_WATER.map((water) => (
                  <ellipse
                    key={`${water.cx}-${water.cy}`}
                    cx={water.cx}
                    cy={water.cy}
                    rx={water.rx}
                    ry={water.ry}
                    transform={`rotate(${water.rotate} ${water.cx} ${water.cy})`}
                    fill="#9dc6d6"
                    stroke="#6d9fb3"
                    strokeWidth={0.9 / view.zoom}
                    opacity="0.92"
                  />
                ))
              : null}

            {(!hideBaseLabels || showRegionAndSeaLabels) && SEA_LABELS.map((sea) => (
              <text
                key={sea.text}
                x={sea.x}
                y={sea.y}
                className="sea-label"
                textAnchor="middle"
                style={{ fontSize: `${sea.size * 0.82}px` }}
                transform={`translate(${sea.x} ${sea.y}) scale(${labelScale}) translate(${-sea.x} ${-sea.y})`}
              >
                {sea.text}
              </text>
            ))}

            {!hideBaseLabels && NEIGHBOUR_LABELS.map((country) => (
              <text
                key={country.text}
                x={country.x}
                y={country.y}
                className="country-label"
                textAnchor="middle"
                transform={`translate(${country.x} ${country.y}) scale(${labelScale}) translate(${-country.x} ${-country.y})`}
              >
                {country.text}
              </text>
            ))}

            {layer === 'physical'
              ? PHYSICAL_LABELS.map((label) => (
                  <text
                    key={label.text}
                    x={label.x}
                    y={label.y}
                    className={`physical-label physical-label--${label.type}`}
                    textAnchor="middle"
                    transform={`translate(${label.x} ${label.y}) scale(${labelScale}) translate(${-label.x} ${-label.y})`}
                  >
                    {label.text}
                  </text>
                ))
              : null}

            {showProvinceLabels
              ? visibleLabels.map((province) => (
                  <text
                    key={province.plateCode}
                    x={province.labelX}
                    y={province.labelY}
                    className={`province-label${layer === 'region' ? ' province-label--on-color' : ''}`}
                    textAnchor="middle"
                    transform={`translate(${province.labelX} ${province.labelY}) scale(${provinceLabelScale}) translate(${-province.labelX} ${-province.labelY})`}
                  >
                    {province.name}
                  </text>
                ))
              : null}

            {Object.entries(revealLabels).map(([rawPlate, name]) => {
              const plate = Number(rawPlate);
              const province = PROVINCE_BY_PLATE.get(plate);
              if (!province) return null;
              const width = Math.max(34, name.length * 6.4 + 16);
              return (
                <g
                  key={`reveal-${plate}`}
                  className="reveal-marker"
                  transform={`translate(${province.labelX} ${province.labelY}) scale(${provinceLabelScale})`}
                  pointerEvents="none"
                >
                  <circle r="4.2" fill="#3f9b6a" stroke="#f7f3e8" strokeWidth="2" />
                  <rect
                    x={-width / 2}
                    y={-29}
                    width={width}
                    height={20}
                    rx={8}
                    fill="#17324d"
                    opacity="0.94"
                  />
                  <text y={-15} textAnchor="middle" fontSize="9.5" fontWeight="800" fill="#fffaf0">
                    {name}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>

        <div className="map-zoom" role="group" aria-label="Harita yakınlaştırma">
          <button type="button" className="icon-button" onClick={handleZoomIn} aria-label="Yakınlaştır">
            +
          </button>
          <button type="button" className="icon-button" onClick={handleZoomOut} aria-label="Uzaklaştır">
            −
          </button>
          <button
            type="button"
            className="icon-button icon-button--subtle"
            onClick={resetView}
            aria-label="Haritayı sıfırla"
            title="Türkiye görünümüne dön"
          >
            ⟲
          </button>
        </div>

        <div className="map-compass" aria-hidden="true">
          <svg viewBox="0 0 58 58">
            <circle cx="29" cy="29" r="24" fill="rgba(247,243,232,0.9)" stroke="rgba(23,50,77,0.2)" />
            <path d="M29 8 34 29 29 50 24 29Z" fill="#e98a47" />
            <path d="M29 8 34 29 29 34.5Z" fill="#c46868" />
            <path d="M29 50 24 29 29 23.5Z" fill="#2a9d8f" />
            <circle cx="29" cy="29" r="3" fill="#17324d" />
            <text x="29" y="5" textAnchor="middle" fontSize="7" fontWeight="900" fill="#17324d">
              K
            </text>
          </svg>
        </div>

        <div className="map-scale" aria-label="Yaklaşık ölçek">
          <span className="map-scale__line" style={{ width: `${scaleBarWidth}px` }} />
          <span>≈ 100 km</span>
        </div>
      </div>

      <p className="map-help">
        <span aria-hidden="true">🖱️</span> Sürükleyerek gez · tekerlek veya iki parmakla yakınlaştır ·
        illere tıklayarak seç
      </p>
    </div>
  );
}
