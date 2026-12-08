import type { AnswerResult, Badge, GameTask } from '../types';
import {
  formatDistance,
  formatNumber,
  directionRotation,
} from '../utils/format';

interface GameFeedbackProps {
  result: AnswerResult;
  task: GameTask;
  onContinue?: () => void;
  continueLabel?: string;
  onAskHint?: () => void;
}

function BadgeToast({ badges }: { badges: Badge[] }) {
  if (!badges.length) return null;
  return (
    <div className="badge-toast" role="status">
      <span className="badge-toast__label">Yeni rozet!</span>
      <div className="badge-toast__items">
        {badges.map((badge) => (
          <span key={badge.code} className="badge-pill" style={{ borderColor: badge.color }}>
            <span aria-hidden="true">{badge.icon}</span>
            {badge.title}
          </span>
        ))}
      </div>
    </div>
  );
}

export function GameFeedback({
  result,
  task,
  onContinue,
  continueLabel,
  onAskHint,
}: GameFeedbackProps) {
  const revealed = result.revealed_target;
  const displayedProvince = revealed ?? result.selected;

  if (result.is_correct && revealed) {
    return (
      <section className="feedback-card feedback-card--correct" aria-live="polite">
        <div className="feedback-card__top">
          <span className="feedback-card__icon" aria-hidden="true">
            ✓
          </span>
          <div>
            <p className="eyebrow">Haritada doğru nokta</p>
            <h3>{task.mode === 'drag_drop' ? `${revealed.name} yerine oturdu!` : 'Harika, doğru ili buldun!'}</h3>
            <p className="feedback-card__lead">
              {revealed.name}, {revealed.region_label} Bölgesi’nde. Şimdi bu konumu bir kez daha
              incele; bir sonraki soruda işine yarayacak.
            </p>
          </div>
        </div>

        <div className="feedback-rewards">
          <span className="reward-pill reward-pill--xp">
            <span aria-hidden="true">⚡</span> +{formatNumber(result.points_earned)} XP
          </span>
          <span className="reward-pill">
            <span aria-hidden="true">🔥</span> {result.streak} seri
          </span>
          {result.new_badges.map((badge) => (
            <span key={badge.code} className="reward-pill" style={{ borderColor: badge.color }}>
              <span aria-hidden="true">{badge.icon}</span> {badge.title}
            </span>
          ))}
        </div>

        <details className="feedback-facts">
          <summary>
            <span aria-hidden="true">📖</span> {revealed.name} coğrafya kartını aç
          </summary>
          <div className="feedback-facts__grid">
            <div>
              <h4>Kısa tanıtım</h4>
              <p>{revealed.summary}</p>
            </div>
            <div>
              <h4>Yeryüzü şekilleri</h4>
              <p>{revealed.geography}</p>
            </div>
            <div>
              <h4>Ekonomi</h4>
              <p>{revealed.economy}</p>
            </div>
            <div>
              <h4>Turizm ve kültür</h4>
              <p>{revealed.tourism}</p>
            </div>
          </div>
          <div className="info-row">
            <span className="info-chip">⛰️ {formatNumber(revealed.elevation_m ?? 0)} m</span>
            <span className="info-chip">
              {revealed.sea ? `🌊 ${revealed.sea}` : '🏞️ Denize kıyısı yok'}
            </span>
            <span className="info-chip">🧭 {revealed.region_label}</span>
          </div>
          {revealed.neighbours.length ? (
            <p className="feedback-facts__neighbours">
              <strong>Komşuları:</strong> {revealed.neighbours.join(', ')}
            </p>
          ) : null}
        </details>

        {onContinue ? (
          <button type="button" className="button button--primary button--wide" onClick={onContinue}>
            {continueLabel ?? 'Sonraki görev'} <span aria-hidden="true">→</span>
          </button>
        ) : null}
      </section>
    );
  }

  return (
    <section className="feedback-card feedback-card--wrong" aria-live="polite">
      <div className="feedback-card__top">
        <span className="feedback-card__icon" aria-hidden="true">
          ✕
        </span>
        <div>
          <p className="eyebrow">
            {task.mode === 'drag_drop' ? 'Henüz doğru sınır değil' : 'Henüz doğru il değil'}
          </p>
          <h3>
            {task.mode === 'drag_drop'
              ? 'Kart başka bir sınıra ait.'
              : result.selected
                ? `${result.selected.name} doğru cevap değil.`
                : 'Yeniden dene.'}
          </h3>
          <p className="feedback-card__lead">{result.feedback}</p>
        </div>
      </div>

      <div className="direction-card" aria-label="Seçtiğin ilden hedefe yön">
        <span
          className="direction-card__arrow"
          style={{ transform: `rotate(${directionRotation(result.bearing_degrees)}deg)` }}
          aria-hidden="true"
        >
          ↑
        </span>
        <div>
          <strong>
            Hedef, {result.direction ? `${result.direction} yönünde` : 'başka bir yönde'}
          </strong>
          <span>
            {displayedProvince ? `${displayedProvince.name} üzerinden ` : ''}
            yaklaşık {formatDistance(result.distance_km)}
          </span>
        </div>
      </div>

      <div className="info-row">
        {result.are_neighbours ? (
          <span className="info-chip info-chip--teal">🤝 Seçtiğin il hedefe komşu</span>
        ) : null}
        {result.same_region ? (
          <span className="info-chip info-chip--blue">🗺️ Aynı bölgede</span>
        ) : null}
        {result.target_region ? (
          <span className="info-chip">💡 Bölge ipucu: {result.target_region}</span>
        ) : null}
        {result.selected ? (
          <span className="info-chip">📍 Seçimin: {result.selected.name}</span>
        ) : null}
      </div>

      <div className="feedback-card__actions">
        <button type="button" className="button button--primary" onClick={onAskHint}>
          <span aria-hidden="true">🧭</span> Rehber Anka’nden ipucu al
        </button>
        <span className="feedback-card__hint">Zorlandığında yeni bir ipucu isteyebilirsin.</span>
      </div>

      <BadgeToast badges={result.new_badges} />
    </section>
  );
}
