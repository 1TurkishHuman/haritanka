import { useEffect, useMemo, useState, type CSSProperties } from 'react';
import { Link } from 'react-router-dom';
import { ApiError, api } from '../api/client';
import { MapLegend } from '../components/MapLegend';
import { ErrorNotice, LoadingBlock } from '../components/StateViews';
import { TurkeyMap } from '../components/TurkeyMap';
import {
  PROVINCE_BY_PLATE,
  REGION_META,
  REGION_ORDER,
  TURKEY_PROVINCES,
  type RegionKey,
} from '../data/turkeyProvincesSvg';
import { MAP_CONCEPTS } from '../data/mapConcepts';
import { usePageTitle } from '../hooks/usePageTitle';
import type { MapLayer, PlateStatus, ProvinceDetail } from '../types';
import { foldTurkish, formatNumber } from '../utils/format';

type RegionFilter = 'all' | RegionKey;

function initialRegion(): RegionFilter {
  const value = new URLSearchParams(window.location.search).get('bolge');
  return value && (REGION_ORDER as string[]).includes(value) ? (value as RegionKey) : 'all';
}

function regionLabel(region: RegionFilter): string {
  return region === 'all' ? 'Tüm Türkiye' : `${REGION_META[region].name} Bölgesi`;
}

export function AtlasPage() {
  usePageTitle('Atlas');
  const [query, setQuery] = useState('');
  const [region, setRegion] = useState<RegionFilter>(initialRegion);
  const [selectedPlate, setSelectedPlate] = useState<number | null>(null);
  const [detail, setDetail] = useState<ProvinceDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailNonce, setDetailNonce] = useState(0);
  const [layer, setLayer] = useState<MapLayer>('region');
  const [showLabels, setShowLabels] = useState(true);

  useEffect(() => {
    if (selectedPlate === null) {
      setDetail(null);
      setDetailError(null);
      setDetailLoading(false);
      return;
    }

    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);

    api
      .province(selectedPlate)
      .then((province) => {
        if (cancelled) return;
        setDetail(province);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setDetail(null);
        setDetailError(
          error instanceof ApiError
            ? error.detail
            : 'İl kartı yüklenemedi. Bağlantını kontrol edip yeniden dene.',
        );
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedPlate, detailNonce]);

  const filtered = useMemo(() => {
    const normalized = foldTurkish(query.trim());
    return TURKEY_PROVINCES.filter((province) => {
      if (region !== 'all' && province.region !== region) return false;
      if (!normalized) return true;
      const haystack = foldTurkish(
        `${province.name} ${province.plateCode} ${REGION_META[province.region].name}`,
      );
      return haystack.includes(normalized);
    }).sort((left, right) => left.plateCode - right.plateCode);
  }, [query, region]);

  const selectedMeta = selectedPlate ? PROVINCE_BY_PLATE.get(selectedPlate) ?? null : null;
  const regionCounts = useMemo(() => {
    const counts: Record<string, number> = { all: TURKEY_PROVINCES.length };
    for (const province of TURKEY_PROVINCES) {
      counts[province.region] = (counts[province.region] ?? 0) + 1;
    }
    return counts;
  }, []);

  const statusByPlate = useMemo<Record<number, PlateStatus>>(
    () => (selectedPlate ? { [selectedPlate]: 'hint' } : {}),
    [selectedPlate],
  );

  function pickRandomProvince() {
    const pool = filtered.length ? filtered : TURKEY_PROVINCES;
    const province = pool[Math.floor(Math.random() * pool.length)];
    setSelectedPlate(province.plateCode);
  }

  function selectNeighbour(name: string) {
    const province = TURKEY_PROVINCES.find((item) => item.name === name);
    if (province) setSelectedPlate(province.plateCode);
  }

  return (
    <div className="page atlas-page">
      <header className="atlas-header">
        <div>
          <p className="eyebrow">
            <span aria-hidden="true">🗺️</span> 81 ilin coğrafya kartı
          </p>
          <h1>Türkiye atlası</h1>
          <p className="atlas-header__lead">
            Haritayı yakınlaştır, katmanları değiştir ve bir ile tıklayarak doğrulanmış
            coğrafya kartını aç. Aradığın ili listeden de bulabilirsin.
          </p>
        </div>
        <div className="atlas-header__actions">
          <button type="button" className="button button--secondary" onClick={pickRandomProvince}>
            <span aria-hidden="true">🎲</span> Rastgele il
          </button>
          <Link to="/oyun" className="button button--primary">
            <span aria-hidden="true">🧭</span> Haritada oyna
          </Link>
        </div>
      </header>

      <section className="atlas-controls" aria-label="Atlas arama ve bölge filtresi">
        <div className="atlas-search">
          <label htmlFor="atlas-search" className="field__label">
            İl ara
          </label>
          <div className="atlas-search__input">
            <span aria-hidden="true">🔎</span>
            <input
              id="atlas-search"
              className="input"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="İl adı, plaka kodu veya bölge yaz…"
              autoComplete="off"
            />
            {query ? (
              <button
                type="button"
                className="icon-button icon-button--subtle"
                aria-label="Aramayı temizle"
                onClick={() => setQuery('')}
              >
                ✕
              </button>
            ) : null}
          </div>
        </div>

        <div className="region-filter" role="group" aria-label="Bölgeye göre filtrele">
          <button
            type="button"
            className={`region-filter__button${region === 'all' ? ' is-active' : ''}`}
            aria-pressed={region === 'all'}
            onClick={() => setRegion('all')}
          >
            Tümü <span>{regionCounts.all}</span>
          </button>
          {REGION_ORDER.map((key) => (
            <button
              key={key}
              type="button"
              className={`region-filter__button${region === key ? ' is-active' : ''}`}
              aria-pressed={region === key}
              onClick={() => setRegion(key)}
              style={{ '--region-color': REGION_META[key].color } as CSSProperties}
            >
              <span className="region-filter__dot" aria-hidden="true" />
              {REGION_META[key].name} <span>{regionCounts[key] ?? 0}</span>
            </button>
          ))}
        </div>

        <p className="atlas-controls__summary" aria-live="polite">
          {regionLabel(region)} · {formatNumber(filtered.length)} il gösteriliyor
        </p>
      </section>

      <div className="atlas-layout">
        <aside className="atlas-sidebar" aria-labelledby="atlas-list-title">
          <div className="atlas-sidebar__heading">
            <div>
              <p className="eyebrow">İl dizini</p>
              <h2 id="atlas-list-title">Bir il seç</h2>
            </div>
            <span className="plate-badge">{filtered.length}</span>
          </div>

          <div className="province-list">
            {filtered.length ? (
              filtered.map((province) => (
                <button
                  key={province.plateCode}
                  type="button"
                  className={`province-list__item${
                    selectedPlate === province.plateCode ? ' is-active' : ''
                  }`}
                  onClick={() => setSelectedPlate(province.plateCode)}
                  aria-pressed={selectedPlate === province.plateCode}
                >
                  <span className="province-list__plate">{province.plateCode}</span>
                  <span className="province-list__text">
                    <strong>{province.name}</strong>
                    <small>{REGION_META[province.region].name}</small>
                  </span>
                  <span
                    className="province-list__dot"
                    style={{ background: REGION_META[province.region].color }}
                    aria-hidden="true"
                  />
                </button>
              ))
            ) : (
              <div className="atlas-empty">
                <span aria-hidden="true">🧭</span>
                <strong>Eşleşen il bulunamadı.</strong>
                <p>Arama kelimesini kısalt veya bölge filtresini tümüne al.</p>
                <button
                  type="button"
                  className="button button--small button--ghost"
                  onClick={() => {
                    setQuery('');
                    setRegion('all');
                  }}
                >
                  Filtreleri temizle
                </button>
              </div>
            )}
          </div>
        </aside>

        <div className="atlas-main">
          <div className="map-card atlas-map-card">
            <div className="atlas-map-card__topline">
              <span>
                <span aria-hidden="true">🖱️</span> Yakınlaştır, gez ve bir ile tıkla
              </span>
              <span className="atlas-map-card__layer">{regionLabel(region)}</span>
            </div>
            <TurkeyMap
              layer={layer}
              showLabels={showLabels}
              onLayerChange={setLayer}
              onLabelsChange={setShowLabels}
              onProvinceClick={setSelectedPlate}
              statusByPlate={statusByPlate}
              focusPlate={selectedPlate}
            />
            <div className="map-card__legend">
              <MapLegend layer={layer} />
            </div>
          </div>

          <section className="atlas-detail" aria-live="polite" aria-busy={detailLoading}>
            {selectedPlate === null ? (
              <div className="atlas-detail__welcome">
                <span className="atlas-detail__welcome-icon" aria-hidden="true">
                  📖
                </span>
                <div>
                  <h2>Coğrafya kartını aç</h2>
                  <p>
                    Haritadaki bir ile tıkla veya soldaki dizinden seç. Her kartta konum,
                    iklim, ekonomi, turizm ve komşu iller bulunur.
                  </p>
                  <div className="atlas-welcome-facts">
                    <span>81 İl</span>
                    <span>7 Bölge</span>
                    <span>1 Ülke</span>
                  </div>
                </div>
              </div>
            ) : detailLoading ? (
              <LoadingBlock label="İl kartı yükleniyor…" />
            ) : detailError ? (
              <ErrorNotice
                message={detailError}
                onRetry={() => setDetailNonce((value) => value + 1)}
              />
            ) : detail ? (
              <>
                <div className="atlas-detail__header">
                  <span className="atlas-detail__plate">{detail.plate_code}</span>
                  <div className="atlas-detail__title">
                    <p className="eyebrow">
                      {detail.region_label} Bölgesi ·{' '}
                      {detail.is_coastal ? `${detail.sea ?? 'Deniz'} kıyısı` : 'İç bölge'}
                    </p>
                    <h2>{detail.name}</h2>
                    <p>{detail.summary}</p>
                  </div>
                  <div className="atlas-detail__facts">
                    <span className="info-chip">⛰️ {formatNumber(detail.elevation_m ?? 0)} m</span>
                    <span className="info-chip">
                      {detail.sea ? `🌊 ${detail.sea}` : '🏞️ Denize kıyısı yok'}
                    </span>
                  </div>
                </div>

                <div className="atlas-detail__grid">
                  <article>
                    <h3>
                      <span aria-hidden="true">⛰️</span> Yeryüzü şekilleri
                    </h3>
                    <p>{detail.geography}</p>
                  </article>
                  <article>
                    <h3>
                      <span aria-hidden="true">🌤️</span> İklim
                    </h3>
                    <p>{detail.climate}</p>
                  </article>
                  <article>
                    <h3>
                      <span aria-hidden="true">🏭</span> Ekonomi
                    </h3>
                    <p>{detail.economy}</p>
                  </article>
                  <article>
                    <h3>
                      <span aria-hidden="true">🏛️</span> Turizm
                    </h3>
                    <p>{detail.tourism}</p>
                  </article>
                  <article>
                    <h3>
                      <span aria-hidden="true">🎭</span> Kültür
                    </h3>
                    <p>{detail.culture}</p>
                  </article>
                  <article>
                    <h3>
                      <span aria-hidden="true">🤝</span> Komşu iller
                    </h3>
                    {detail.neighbours.length ? (
                      <div className="atlas-neighbours">
                        {detail.neighbours.map((name) => (
                          <button
                            key={name}
                            type="button"
                            className="chip-button"
                            onClick={() => selectNeighbour(name)}
                          >
                            {name}
                          </button>
                        ))}
                      </div>
                    ) : (
                      <p>Bu ilin kara komşusu yok.</p>
                    )}
                  </article>
                </div>

                <div className="atlas-detail__actions">
                  <button
                    type="button"
                    className="button button--small button--ghost"
                    onClick={() => setSelectedPlate(null)}
                  >
                    Kartı kapat
                  </button>
                  <Link
                    to={`/oyun?mode=city_finder&category=yon_bolge_komsular`}
                    className="button button--small button--primary"
                  >
                    Bu bilgiyle oyna <span aria-hidden="true">→</span>
                  </Link>
                </div>
              </>
            ) : (
              <div className="atlas-detail__welcome">
                <span className="atlas-detail__welcome-icon" aria-hidden="true">
                  🧭
                </span>
                <div>
                  <h2>{selectedMeta?.name ?? 'İl seç'}</h2>
                  <p>İl kartı için haritadaki sınıra tıkla.</p>
                </div>
              </div>
            )}
          </section>
        </div>
      </div>

      <section className="atlas-concepts" aria-labelledby="atlas-concepts-title">
        <div className="section-heading section-heading--left">
          <p className="eyebrow">Harita okuma köşesi</p>
          <h2 id="atlas-concepts-title">Haritayı okumanın beş anahtarı</h2>
          <p>Kartı aç, örneği haritada katman değiştirerek gör.</p>
        </div>
        <div className="concept-grid">
          {MAP_CONCEPTS.map((concept) => (
            <details key={concept.id} className="concept-card">
              <summary>
                <span className="concept-card__icon" aria-hidden="true">
                  {concept.icon}
                </span>
                <span>
                  <strong>{concept.title}</strong>
                  <small>{concept.summary}</small>
                </span>
                <span className="concept-card__chevron" aria-hidden="true">
                  ▾
                </span>
              </summary>
              <div className="concept-card__body">
                <p>{concept.detail}</p>
                {concept.layer ? (
                  <button
                    type="button"
                    className="text-button"
                    onClick={() => {
                      setLayer(concept.layer as MapLayer);
                      document
                        .querySelector('.atlas-map-card')
                        ?.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    }}
                  >
                    Haritada {layer === concept.layer ? 'açık' : 'göster'} <span aria-hidden="true">→</span>
                  </button>
                ) : null}
              </div>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}
