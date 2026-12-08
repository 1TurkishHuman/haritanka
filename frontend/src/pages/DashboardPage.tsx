import { useEffect, useState, type CSSProperties } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError, api } from '../api/client';
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/StateViews';
import { ProgressRing } from '../components/ProgressRing';
import { useLearner } from '../context/LearnerContext';
import { usePageTitle } from '../hooks/usePageTitle';
import type { ProgressDashboard } from '../types';
import {
  CATEGORY_META,
  MODE_META,
  accuracyTone,
  formatDate,
  formatNumber,
  knowledgeLevelLabel,
  relativeTime,
} from '../utils/format';

function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.detail
    : 'İlerleme panosu yüklenemedi. Bağlantını kontrol edip yeniden dene.';
}

export function DashboardPage() {
  usePageTitle('İlerleme');
  const {
    learner,
    loading: profileLoading,
    openOnboarding,
  } = useLearner();
  const navigate = useNavigate();
  const [dashboard, setDashboard] = useState<ProgressDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (profileLoading) return;
    if (!learner) {
      openOnboarding();
      navigate('/atlas', { replace: true });
    }
  }, [learner, profileLoading, openOnboarding, navigate]);

  useEffect(() => {
    if (!learner?.id) {
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    api
      .dashboard(learner.id)
      .then((data) => {
        if (cancelled) return;
        setDashboard(data);
      })
      .catch((caught: unknown) => {
        if (cancelled) return;
        setError(errorMessage(caught));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [learner?.id, reloadKey]);

  if (profileLoading || (!learner && !error)) {
    return (
      <div className="page">
        <LoadingBlock label="İlerlemen hazırlanıyor…" />
      </div>
    );
  }

  if (!learner) return null;

  if (loading && !dashboard) {
    return (
      <div className="page">
        <LoadingBlock label="XP, rozetler ve bölge ilerlemen getiriliyor…" />
      </div>
    );
  }

  if (error && !dashboard) {
    return (
      <div className="page dashboard-page">
        <ErrorNotice message={error} onRetry={() => setReloadKey((value) => value + 1)} />
      </div>
    );
  }

  if (!dashboard) return null;

  const {
    learner: profile,
    level,
    overview,
    regions,
    categories,
    difficult_provinces: difficultProvinces,
    confusions,
    badges,
    recent_attempts: recentAttempts,
    adaptation,
    recommended_mode: recommendedMode,
  } = dashboard;

  const earnedBadges = badges.filter((badge) => badge.earned).length;
  const recommendationMeta = MODE_META[recommendedMode];
  const recommendationCategory = CATEGORY_META[adaptation.focus_category];

  function startRecommended() {
    const params = new URLSearchParams({ mode: recommendedMode });
    params.set('category', adaptation.focus_category);
    navigate(`/oyun?${params.toString()}`);
  }

  return (
    <div className="page dashboard-page">
      <header className="dashboard-hero">
        <div className="dashboard-hero__identity">
          <span className="dashboard-hero__avatar" aria-hidden="true">
            {profile.avatar}
          </span>
          <div>
            <p className="eyebrow">
              <span aria-hidden="true">📈</span> Kişisel keşif defteri
            </p>
            <h1>{profile.display_name}, işte haritadaki izin.</h1>
            <p className="dashboard-hero__lead">
              {knowledgeLevelLabel(profile.knowledge_level)} · {level.title} · {formatNumber(profile.total_xp)} XP
              {profile.current_streak > 0 ? ` · 🔥 ${profile.current_streak} seri` : ''}
            </p>
            <div className="dashboard-hero__actions">
              <button type="button" className="button button--primary" onClick={startRecommended}>
                <span aria-hidden="true">{recommendationMeta.icon}</span> Önerilen tura başla
              </button>
              <Link to="/atlas" className="button button--secondary">
                <span aria-hidden="true">🗺️</span> Atlası aç
              </Link>
              <button
                type="button"
                className="button button--ghost button--small"
                onClick={() => setReloadKey((value) => value + 1)}
                disabled={loading}
              >
                {loading ? 'Yenileniyor…' : 'Yenile'}
              </button>
            </div>
          </div>
        </div>

        <div className="dashboard-hero__level">
          <ProgressRing
            percent={level.progress_percent}
            size={116}
            stroke={10}
            color="var(--color-orange)"
            label={`${level.level}`}
            sublabel="seviye"
          />
          <div>
            <strong>{level.title}</strong>
            <span>
              {formatNumber(level.xp_in_level)} / {formatNumber(level.xp_for_next)} XP
            </span>
            <span>Sonraki seviyeye {formatNumber(profile.xp_to_next_level)} XP</span>
          </div>
        </div>
      </header>

      <section className="stat-grid" aria-label="Genel istatistikler">
        <article className="stat-card stat-card--xp">
          <span className="stat-card__icon" aria-hidden="true">
            ⚡
          </span>
          <div>
            <strong>{formatNumber(overview.correct)}</strong>
            <span>doğru keşif</span>
          </div>
          <small>{formatNumber(profile.total_xp)} toplam XP</small>
        </article>
        <article className="stat-card stat-card--accuracy">
          <span className="stat-card__icon" aria-hidden="true">
            🎯
          </span>
          <div>
            <strong>%{overview.accuracy}</strong>
            <span>isabet oranı</span>
          </div>
          <small>
            {formatNumber(overview.correct)} / {formatNumber(overview.attempts)} deneme
          </small>
        </article>
        <article className="stat-card stat-card--discovery">
          <span className="stat-card__icon" aria-hidden="true">
            🗺️
          </span>
          <div>
            <strong>
              {overview.provinces_discovered}
              <em> / {overview.provinces_total}</em>
            </strong>
            <span>keşfedilen il</span>
          </div>
          <div className="stat-card__bar" aria-hidden="true">
            <span
              style={{
                width: `${
                  overview.provinces_total
                    ? (overview.provinces_discovered / overview.provinces_total) * 100
                    : 0
                }%`,
              }}
            />
          </div>
        </article>
        <article className="stat-card stat-card--session">
          <span className="stat-card__icon" aria-hidden="true">
            🏁
          </span>
          <div>
            <strong>{formatNumber(overview.sessions_completed)}</strong>
            <span>tamamlanan tur</span>
          </div>
          <small>
            Ortalama {overview.average_response_seconds.toFixed(1)} sn · {overview.hints_used} ipucu
          </small>
        </article>
      </section>

      <section className="adaptation-card" aria-labelledby="adaptation-title">
        <div className="adaptation-card__mark" aria-hidden="true">
          🧭
        </div>
        <div className="adaptation-card__copy">
          <p className="eyebrow">Sana özel sıradaki adım</p>
          <h2 id="adaptation-title">
            {adaptation.focus_region_label} odağında {adaptation.difficulty_label.toLocaleLowerCase('tr-TR')}{' '}
            bir tur hazır.
          </h2>
          <p>{adaptation.message}</p>
          <p className="adaptation-card__tip">
            <span aria-hidden="true">💡</span> {adaptation.next_step_tip}
          </p>
          <div className="adaptation-card__chips">
            <span className="chip">🎚️ {adaptation.difficulty_label}</span>
            <span className="chip">📍 {adaptation.focus_region_label}</span>
            <span className="chip">
              {recommendationCategory.icon} {adaptation.focus_category_label}
            </span>
            <span className="chip">
              {recommendationMeta.icon} {recommendationMeta.label}
            </span>
          </div>
        </div>
        <button type="button" className="button button--primary" onClick={startRecommended}>
          Bu turu başlat <span aria-hidden="true">→</span>
        </button>
      </section>

      {error ? (
        <div className="notice notice--danger" role="alert">
          <span aria-hidden="true">⚠️</span>
          <div>
            <strong>Pano yenilenemedi.</strong>
            <p>{error}</p>
          </div>
          <button type="button" className="text-button" onClick={() => setReloadKey((value) => value + 1)}>
            Yeniden dene
          </button>
        </div>
      ) : null}

      <div className="dashboard-grid">
        <section className="panel panel--regions" aria-labelledby="regions-title">
          <div className="panel__heading">
            <div>
              <p className="eyebrow">Bölge haritası</p>
              <h2 id="regions-title">Yedi bölgede ilerleme</h2>
            </div>
            <span className="panel__meta">{overview.provinces_discovered}/81 il</span>
          </div>
          <div className="region-progress-list">
            {regions.map((region) => (
              <Link
                key={region.key}
                to={`/atlas?bolge=${region.key}`}
                className="region-progress"
                title={`${region.name} bölgesini atlasta aç`}
              >
                <span
                  className="region-progress__dot"
                  style={{ background: region.color }}
                  aria-hidden="true"
                />
                <div className="region-progress__body">
                  <div className="region-progress__line">
                    <strong>{region.name}</strong>
                    <span>
                      {region.completed}/{region.total} il · %{region.percent}
                    </span>
                  </div>
                  <div className="progress-bar" aria-hidden="true">
                    <span style={{ width: `${region.percent}%`, background: region.color }} />
                  </div>
                  <div className="region-progress__meta">
                    <span>{formatNumber(region.attempts)} deneme</span>
                    <span className={`tone tone--${accuracyTone(region.accuracy)}`}>
                      %{region.accuracy} isabet
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </section>

        <section className="panel panel--categories" aria-labelledby="categories-title">
          <div className="panel__heading">
            <div>
              <p className="eyebrow">Öğrenme alanları</p>
              <h2 id="categories-title">Hangi beceri büyüyor?</h2>
            </div>
          </div>
          <div className="category-progress-list">
            {categories.map((category) => {
              const meta = CATEGORY_META[category.key];
              return (
                <article key={category.key} className="category-progress">
                  <span
                    className="category-progress__icon"
                    style={{ background: `${meta.color}18`, color: meta.color }}
                    aria-hidden="true"
                  >
                    {meta.icon}
                  </span>
                  <div className="category-progress__body">
                    <div className="category-progress__heading">
                      <strong>{category.label}</strong>
                      <span className={`tone tone--${accuracyTone(category.accuracy)}`}>
                        %{category.accuracy}
                      </span>
                    </div>
                    <div className="progress-bar progress-bar--thin" aria-hidden="true">
                      <span style={{ width: `${category.accuracy}%`, background: meta.color }} />
                    </div>
                    <p>
                      {formatNumber(category.attempts)} deneme · {category.correct} doğru ·{' '}
                      <strong>{category.strength}</strong>
                    </p>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        <section className="panel panel--difficult" aria-labelledby="difficult-title">
          <div className="panel__heading">
            <div>
              <p className="eyebrow">Tekrar fırsatı</p>
              <h2 id="difficult-title">Zorlanılan iller</h2>
            </div>
          </div>
          {difficultProvinces.length ? (
            <ul className="province-performance-list">
              {difficultProvinces.map((province) => (
                <li key={province.plate_code}>
                  <span className="plate-badge">{province.plate_code}</span>
                  <div>
                    <strong>{province.name}</strong>
                    <span>{province.region_label} Bölgesi</span>
                  </div>
                  <span className={`tone tone--${accuracyTone(province.accuracy)}`}>
                    %{province.accuracy}
                  </span>
                  <small>
                    {province.attempts} deneme · {province.avg_response_seconds.toFixed(1)} sn
                  </small>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon="🌱"
              title="Şimdilik zorlanılan il yok"
              description="Denemelerinde tekrar gerektiren bir il görünmüyor. Yeni turlarda zorlandığın yerler burada belirir."
              action={
                <Link to="/oyun" className="button button--small button--primary">
                  İlk turu başlat
                </Link>
              }
            />
          )}
        </section>

        <section className="panel panel--confusions" aria-labelledby="confusions-title">
          <div className="panel__heading">
            <div>
              <p className="eyebrow">Karıştırılan sınırlar</p>
              <h2 id="confusions-title">Sık yapılan seçimler</h2>
            </div>
          </div>
          {confusions.length ? (
            <ul className="confusion-list">
              {confusions.map((confusion) => (
                <li key={`${confusion.target.plate_code}-${confusion.selected.plate_code}`}>
                  <span className="confusion-list__icon" aria-hidden="true">
                    🔀
                  </span>
                  <p>
                    <strong>{confusion.target.name}</strong> sorulurken{' '}
                    <strong>{confusion.selected.name}</strong> seçildi.
                  </p>
                  <span className="confusion-list__count">{confusion.count}×</span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon="🧭"
              title="Karıştırılan il yok"
              description="Yanlış cevaplar da öğrenmenin parçası. Birkaç tur sonra burada tekrar eden seçimleri göreceksin."
            />
          )}
        </section>
      </div>

      <section className="panel panel--badges" aria-labelledby="badges-title">
        <div className="panel__heading">
          <div>
            <p className="eyebrow">Keşif rozetleri</p>
            <h2 id="badges-title">
              {earnedBadges} / {badges.length} rozet kazanıldı
            </h2>
          </div>
          <div className="panel__meta">
            {badges.length ? (
              <div className="badge-progress" aria-hidden="true">
                <span style={{ width: `${(earnedBadges / badges.length) * 100}%` }} />
              </div>
            ) : null}
          </div>
        </div>
        {badges.length ? (
          <div className="badge-grid">
            {badges.map((badge) => (
              <article
                key={badge.code}
                className={`badge-card${badge.earned ? ' is-earned' : ' is-locked'}`}
                style={{ '--badge-color': badge.color } as CSSProperties}
              >
                <span className="badge-card__icon" aria-hidden="true">
                  {badge.earned ? badge.icon : '🔒'}
                </span>
                <div>
                  <strong>{badge.title}</strong>
                  <p>{badge.description}</p>
                  <small>
                    {badge.earned
                      ? badge.earned_at
                        ? `Kazanıldı · ${formatDate(badge.earned_at)}`
                        : 'Kazanıldı'
                      : 'Henüz kazanılmadı'}
                  </small>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="🏅"
            title="Rozetler hazırlanıyor"
            description="İlk doğru cevabınla birlikte rozet yolculuğun başlayacak."
          />
        )}
      </section>

      <section className="panel panel--attempts" aria-labelledby="attempts-title">
        <div className="panel__heading">
          <div>
            <p className="eyebrow">Son hareketler</p>
            <h2 id="attempts-title">Son denemeler</h2>
          </div>
          <Link to="/oyun" className="text-button">
            Yeni tura çık <span aria-hidden="true">→</span>
          </Link>
        </div>
        {recentAttempts.length ? (
          <div className="attempt-table" role="table" aria-label="Son cevap denemeleri">
            <div className="attempt-table__head" role="row">
              <span role="columnheader">İl</span>
              <span role="columnheader">Seçim</span>
              <span role="columnheader">Alan</span>
              <span role="columnheader">Sonuç</span>
              <span role="columnheader">Zaman</span>
            </div>
            {recentAttempts.map((attempt) => {
              const categoryMeta = CATEGORY_META[attempt.category];
              return (
                <div key={attempt.id} className="attempt-row" role="row">
                  <span role="cell">
                    <strong>{attempt.target.name}</strong>
                    <small>{attempt.target.plate_code}</small>
                  </span>
                  <span role="cell">
                    {attempt.selected ? attempt.selected.name : '—'}
                  </span>
                  <span role="cell">
                    <span className="attempt-row__category">
                      <span aria-hidden="true">{categoryMeta.icon}</span> {categoryMeta.short}
                    </span>
                  </span>
                  <span role="cell">
                    <span className={`result-chip result-chip--${attempt.is_correct ? 'correct' : 'wrong'}`}>
                      {attempt.is_correct ? '✓ Doğru' : '✕ Yanlış'}
                    </span>
                  </span>
                  <span role="cell">
                    <span title={formatDate(attempt.created_at)}>
                      {relativeTime(attempt.created_at)}
                    </span>
                    <small>{attempt.response_seconds.toFixed(1)} sn</small>
                  </span>
                </div>
              );
            })}
          </div>
        ) : (
          <EmptyState
            icon="🗺️"
            title="Henüz deneme yok"
            description="İlk ilini bulduğunda cevap geçmişin burada listelenecek."
            action={
              <Link to="/oyun" className="button button--small button--primary">
                Oyunu aç
              </Link>
            }
          />
        )}
      </section>

      <p className="dashboard-footnote">
        <span aria-hidden="true">🔒</span> İlerlemen bu cihazdaki öğrenci profiline bağlıdır.
        Cevap doğruluğu ve istatistikler sunucuda deterministik kurallarla hesaplanır.
      </p>
    </div>
  );
}
