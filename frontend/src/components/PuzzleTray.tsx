import { REGION_META } from '../data/turkeyProvincesSvg';
import type { AnswerResult, GameTask } from '../types';

interface PuzzleTrayProps {
  tasks: GameTask[];
  results: Record<string, AnswerResult>;
  activeTaskId: string | null;
  onSelect: (taskId: string) => void;
  disabled?: boolean;
}

export function PuzzleTray({
  tasks,
  results,
  activeTaskId,
  onSelect,
  disabled = false,
}: PuzzleTrayProps) {
  const completed = tasks.filter((task) => results[task.id]?.is_correct).length;

  if (!tasks.length) return null;

  return (
    <section className="puzzle-tray" aria-labelledby="puzzle-tray-title">
      <div className="puzzle-tray__header">
        <div>
          <p className="eyebrow">Sürükle-bırak turu</p>
          <h2 id="puzzle-tray-title">İl kartları</h2>
        </div>
        <span className="puzzle-tray__count">
          {completed}/{tasks.length} yerleşti
        </span>
      </div>
      <p className="puzzle-tray__help">
        Kartı sürükleyip haritadaki sınıra bırak veya karta dokun, sonra ili seç.
      </p>
      <div className="puzzle-tray__cards">
        {tasks.map((task) => {
          const piece = task.piece;
          if (!piece) return null;
          const result = results[task.id];
          const isComplete = Boolean(result?.is_correct);
          return (
            <button
              key={task.id}
              type="button"
              className={[
                'puzzle-card',
                activeTaskId === task.id ? 'is-active' : '',
                isComplete ? 'is-complete' : '',
                result && !result.is_correct ? 'is-tried' : '',
              ]
                .filter(Boolean)
                .join(' ')}
              draggable={!disabled && !isComplete}
              onDragStart={(event) => {
                if (disabled || isComplete) {
                  event.preventDefault();
                  return;
                }
                event.dataTransfer.setData('text/plain', task.id);
                event.dataTransfer.effectAllowed = 'move';
                onSelect(task.id);
              }}
              onClick={() => {
                if (!disabled && !isComplete) onSelect(task.id);
              }}
              disabled={disabled || isComplete}
              aria-pressed={activeTaskId === task.id}
              aria-label={`${piece.name} kartı. ${
                isComplete ? 'Yerleştirildi.' : 'Seçmek için tıkla, haritaya sürükle.'
              }`}
            >
              <span
                className="puzzle-card__region"
                style={{ background: REGION_META[piece.region].color }}
                aria-hidden="true"
              />
              <span className="puzzle-card__plate">{piece.plate_code}</span>
              <span className="puzzle-card__name">{piece.name}</span>
              <span className="puzzle-card__drag" aria-hidden="true">
                {isComplete ? '✓' : '⠿'}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
