import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError, api } from '../api/client';
import { AICompanion } from '../components/AICompanion';
import { GameFeedback } from '../components/GameFeedback';
import { MapLegend } from '../components/MapLegend';
import { ProgressRing } from '../components/ProgressRing';
import { ProvincePicker } from '../components/ProvincePicker';
import { PuzzleTray } from '../components/PuzzleTray';
import { LoadingBlock, ErrorNotice } from '../components/StateViews';
import { TurkeyMap } from '../components/TurkeyMap';
import { SESSION_PREFIX, useLearner } from '../context/LearnerContext';
import { usePageTitle } from '../hooks/usePageTitle';
import type {
  AnswerResult,
  CategoryKey,
  GameMode,
  GameTask,
  MapLayer,
  PlateStatus,
  SessionSummary,
} from '../types';import {
  CATEGORY_META,
  MODE_META,
  formatNumber,
} from '../utils/format';

const MODES: GameMode[] = ['city_finder', 'drag_drop'];
const CATEGORIES = Object.keys(CATEGORY_META) as CategoryKey[];
const DEFAULT_MODE: GameMode = 'city_finder';

function parseMode(value: string | null): GameMode | null {
  return value === 'city_finder' || value === 'drag_drop' ? value : null;
}

function parseCategory(value: string | null): CategoryKey | null {
  return value && (CATEGORIES as string[]).includes(value)
    ? (value as CategoryKey)
    : null;
}

function readError(error: unknown): string {
  return error instanceof ApiError
    ? error.detail
    : 'Beklenmeyen bir aksaklık oldu. Lütfen yeniden dene.';
}

function sessionKey(learnerId: string): string {
  return `${SESSION_PREFIX}${learnerId}`;
}

function rememberSession(learnerId: string, sessionId: string) {
  try {
    window.sessionStorage.setItem(sessionKey(learnerId), sessionId);
  } catch {
    // Depolama kapalıysa oyun akışı devam eder.
  }
}

export function GamePage() {
  usePageTitle('Oyna');
  const {
    learner,
    loading: profileLoading,
    openOnboarding,
    applySession,
  } = useLearner();
  const navigate = useNavigate();
  const location = useLocation();
  const requestedRef = useRef<{ mode: GameMode | null; category: CategoryKey | null }>({
    mode: parseMode(new URLSearchParams(location.search).get('mode')),
    category: parseCategory(new URLSearchParams(location.search).get('category')),
  });

  const [bootNonce, setBootNonce] = useState(0);
  const [booting, setBooting] = useState(true);
  const [contentLoading, setContentLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [ending, setEnding] = useState(false);
  const [bootError, setBootError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const [session, setSession] = useState<SessionSummary | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [mode, setMode] = useState<GameMode>(DEFAULT_MODE);
  const [category, setCategory] = useState<CategoryKey | null>(null);
  const [task, setTask] = useState<GameTask | null>(null);
  const [puzzleTasks, setPuzzleTasks] = useState<GameTask[]>([]);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, AnswerResult>>({});
  const [feedback, setFeedback] = useState<AnswerResult | null>(null);
  const [feedbackTaskId, setFeedbackTaskId] = useState<string | null>(null);

  const [layer, setLayer] = useState<MapLayer>('region');
  const [showLabels, setShowLabels] = useState(true);

  const startedAtRef = useRef<Record<string, number>>({});
  const toastTimer = useRef<number | null>(null);
  const aiPanelRef = useRef<HTMLDivElement>(null);
  const feedbackRef = useRef<HTMLDivElement>(null);

  const showToast = useCallback((message: string) => {
    setToast(message);
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 2800);
  }, []);

  useEffect(
    () => () => {
      if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
    },
    [],
  );

  useEffect(() => {
    if (!feedback) return;
    const frame = window.requestAnimationFrame(() => {
      feedbackRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [feedback]);

  useEffect(() => {
    if (profileLoading) return;
    if (!learner) {
      openOnboarding();
      navigate('/', { replace: true });
    }
  }, [learner, profileLoading, openOnboarding, navigate]);

  const fetchContent = useCallback(
    async (id: string, requestedMode: GameMode, requestedCategory: CategoryKey | null) => {
      setContentLoading(true);
      try {
        if (requestedMode === 'drag_drop') {
          const round = await api.puzzleRound(id, requestedCategory, 5);
          setTask(null);
          setPuzzleTasks(round.tasks);
          setActiveTaskId(round.tasks[0]?.id ?? null);
          setResults({});
          setFeedback(null);
          setFeedbackTaskId(null);
          setSession(round.session);
          applySession(round.session);
          const now = performance.now();
          const starts: Record<string, number> = {};
          for (const item of round.tasks) starts[item.id] = now;
          startedAtRef.current = starts;
        } else {
          const envelope = await api.nextTask(id, requestedMode, requestedCategory);
          setTask(envelope.task);
          setPuzzleTasks([]);
          setActiveTaskId(null);
          setResults({});
          setFeedback(null);
          setFeedbackTaskId(null);
          setSession(envelope.session);
          applySession(envelope.session);
          startedAtRef.current = { [envelope.task.id]: performance.now() };
        }
      } finally {
        setContentLoading(false);
      }
    },
    [applySession],
  );

  useEffect(() => {
    if (!learner) return;
    const learnerId = learner.id;
    let cancelled = false;
    const requested = requestedRef.current;

    async function boot() {
      setBooting(true);
      setBootError(null);
      setNotice(null);
      setTask(null);
      setPuzzleTasks([]);
      setActiveTaskId(null);
      setResults({});
      setFeedback(null);
      setFeedbackTaskId(null);

      try {
        let summary: SessionSummary | null = null;
        const stored = window.sessionStorage.getItem(sessionKey(learnerId));
        if (stored) {
          try {
            const resumed = await api.getSession(stored);
            if (resumed.session.is_active) {
              summary = resumed.session;
            } else {
              window.sessionStorage.removeItem(sessionKey(learnerId));
            }
          } catch (error) {
            if (error instanceof ApiError && error.status === 404) {
              window.sessionStorage.removeItem(sessionKey(learnerId));
            } else {
              throw error;
            }
          }
        }

        let desiredMode: GameMode =
          summary?.preferred_mode ?? requested.mode ?? DEFAULT_MODE;
        let desiredCategory: CategoryKey | null =
          summary?.preferred_category ?? requested.category ?? null;

        if (summary) {
          const modeChanged =
            requested.mode !== null && requested.mode !== summary.preferred_mode;
          const categoryChanged =
            requested.category !== null &&
            requested.category !== summary.preferred_category;
          if (modeChanged || categoryChanged) {
            desiredMode = requested.mode ?? desiredMode;
            desiredCategory = requested.category ?? desiredCategory;
            summary = await api.updatePreferences(summary.id, desiredMode, desiredCategory);
          }
        } else {
          const created = await api.createSession(
            learnerId,
            requested.mode ?? DEFAULT_MODE,
            requested.category,
          );
          summary = created.session;
          rememberSession(learnerId, summary.id);
        }

        desiredMode = summary.preferred_mode ?? desiredMode;
        desiredCategory = summary.preferred_category ?? null;
        if (cancelled) return;
        setSession(summary);
        setSessionId(summary.id);
        setMode(desiredMode);
        setCategory(desiredCategory);
        await fetchContent(summary.id, desiredMode, desiredCategory);
      } catch (error) {
        if (!cancelled) setBootError(readError(error));
      } finally {
        if (!cancelled) setBooting(false);
      }
    }

    void boot();
    return () => {
      cancelled = true;
    };
  }, [learner?.id, bootNonce, fetchContent]);

  const activePuzzleTask = useMemo(
    () => puzzleTasks.find((item) => item.id === activeTaskId) ?? null,
    [puzzleTasks, activeTaskId],
  );

  const feedbackTask = useMemo(
    () => puzzleTasks.find((item) => item.id === feedbackTaskId) ?? null,
    [puzzleTasks, feedbackTaskId],
  );

  const displayTask =
    mode === 'city_finder' ? task : activePuzzleTask ?? feedbackTask;

  const allPuzzlesComplete = useMemo(
    () =>
      puzzleTasks.length > 0 &&
      puzzleTasks.every((item) => results[item.id]?.is_correct),
    [puzzleTasks, results],
  );

  const aiTask = useMemo(() => {
    if (mode === 'city_finder') return task;
    return activePuzzleTask ?? feedbackTask;
  }, [mode, task, activePuzzleTask, feedbackTask]);

  const aiCompleted = Boolean(aiTask && results[aiTask.id]?.is_correct);
  const aiSelectedPlate =
    aiTask && feedbackTaskId === aiTask.id && feedback && !feedback.is_correct
      ? feedback.selected?.plate_code ?? null
      : null;

  const statusByPlate = useMemo(() => {
    const statuses: Record<number, PlateStatus> = {};
    for (const result of Object.values(results)) {
      if (result.is_correct && result.revealed_target) {
        statuses[result.revealed_target.plate_code] = 'correct';
      }
    }
    if (feedback && !feedback.is_correct && feedback.selected) {
      statuses[feedback.selected.plate_code] = 'wrong';
    }
    return statuses;
  }, [results, feedback]);

  const revealLabels = useMemo(() => {
    const labels: Record<number, string> = {};
    for (const result of Object.values(results)) {
      if (result.is_correct && result.revealed_target) {
        labels[result.revealed_target.plate_code] = result.revealed_target.name;
      }
    }
    return labels;
  }, [results]);

  const nextIncompletePuzzle = useMemo(
    () => puzzleTasks.find((item) => !results[item.id]?.is_correct) ?? null,
    [puzzleTasks, results],
  );

  const selectPuzzleTask = useCallback((taskId: string) => {
    setActiveTaskId(taskId);
    setFeedback(null);
    setFeedbackTaskId(null);
    if (!startedAtRef.current[taskId]) {
      startedAtRef.current[taskId] = performance.now();
    }
  }, []);

  async function submitAnswer(taskId: string, plateCode: number) {
    if (!sessionId || submitting || contentLoading) return;
    const currentTask =
      mode === 'city_finder'
        ? task
        : puzzleTasks.find((item) => item.id === taskId) ?? null;
    if (!currentTask) return;
    if (results[taskId]?.is_correct) {
      showToast('Bu görev tamamlandı. Devam düğmesini kullan.');
      return;
    }

    const startedAt = startedAtRef.current[taskId] ?? performance.now();
    const responseMs = Math.min(
      600_000,
      Math.max(0, Math.round(performance.now() - startedAt)),
    );

    setSubmitting(true);
    setNotice(null);
    try {
      const result = await api.answer(sessionId, {
        task_id: taskId,
        selected_plate: plateCode,
        response_ms: responseMs,
        hints_used: currentTask.hints_used,
      });
      setResults((current) => ({ ...current, [taskId]: result }));
      setFeedback(result);
      setFeedbackTaskId(taskId);
      setSession(result.session);
      applySession(result.session);
      setTask((current) =>
        current && current.id === taskId
          ? { ...current, attempts: current.attempts + 1 }
          : current,
      );
      setPuzzleTasks((current) =>
        current.map((item) =>
          item.id === taskId ? { ...item, attempts: item.attempts + 1 } : item,
        ),
      );
      if (result.is_correct) {
        if (mode === 'drag_drop') setActiveTaskId(null);
      } else {
        startedAtRef.current[taskId] = performance.now();
      }
    } catch (error) {
      setNotice(readError(error));
    } finally {
      setSubmitting(false);
    }
  }

  function handleProvinceClick(plateCode: number) {
    if (booting || contentLoading || submitting) return;
    if (mode === 'city_finder') {
      if (!task) return;
      void submitAnswer(task.id, plateCode);
      return;
    }
    if (!activeTaskId) {
      if (allPuzzlesComplete) {
        showToast('Tur tamamlandı. Yeni tura geçebilirsin.');
      } else {
        showToast('Önce haritaya yerleştirmek istediğin il kartını seç.');
      }
      return;
    }
    void submitAnswer(activeTaskId, plateCode);
  }

  function handleProvinceDrop(plateCode: number, taskId: string) {
    if (mode !== 'drag_drop' || contentLoading || submitting) return;
    if (!puzzleTasks.some((item) => item.id === taskId)) return;
    setActiveTaskId(taskId);
    setFeedback(null);
    setFeedbackTaskId(null);
    if (!startedAtRef.current[taskId]) {
      startedAtRef.current[taskId] = performance.now();
    }
    void submitAnswer(taskId, plateCode);
  }

  async function changeMode(nextMode: GameMode) {
    if (!sessionId || nextMode === mode || contentLoading || submitting) return;
    const previous = mode;
    setMode(nextMode);
    setContentLoading(true);
    setNotice(null);
    try {
      const updated = await api.updatePreferences(sessionId, nextMode, category);
      setSession(updated);
      applySession(updated);
      await fetchContent(sessionId, nextMode, category);
    } catch (error) {
      setMode(previous);
      setNotice(readError(error));
      setContentLoading(false);
    }
  }

  async function changeCategory(nextCategory: CategoryKey | null) {
    if (!sessionId || nextCategory === category || contentLoading || submitting) return;
    const previous = category;
    setCategory(nextCategory);
    setContentLoading(true);
    setNotice(null);
    try {
      const updated = await api.updatePreferences(sessionId, mode, nextCategory);
      setSession(updated);
      applySession(updated);
      await fetchContent(sessionId, mode, nextCategory);
    } catch (error) {
      setCategory(previous);
      setNotice(readError(error));
      setContentLoading(false);
    }
  }

  async function handleNextContent() {
    if (!sessionId) return;
    setNotice(null);
    try {
      await fetchContent(sessionId, mode, category);
    } catch (error) {
      setNotice(readError(error));
    }
  }

  function handleContinue() {
    if (mode === 'drag_drop' && !allPuzzlesComplete && nextIncompletePuzzle) {
      selectPuzzleTask(nextIncompletePuzzle.id);
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    if (mode === 'drag_drop' && allPuzzlesComplete) {
      showToast('Yeni bulmaca turu hazırlanıyor.');
    }
    void handleNextContent();
  }

  function handleHintUsed(taskId: string) {
    setTask((current) =>
      current && current.id === taskId
        ? { ...current, hints_used: current.hints_used + 1 }
        : current,
    );
    setPuzzleTasks((current) =>
      current.map((item) =>
        item.id === taskId ? { ...item, hints_used: item.hints_used + 1 } : item,
      ),
    );
  }

  function scrollToAi() {
    aiPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  async function handleEndSession() {
    if (!sessionId || ending) return;
    const confirmed = window.confirm(
      'Oturumu bitirip ilerleme panona dönmek ister misin? XP ve rozetlerin kaydedilecek.',
    );
    if (!confirmed) return;
    setEnding(true);
    setNotice(null);
    try {
      const ended = await api.endSession(sessionId);
      applySession(ended.session);
      if (learner) window.sessionStorage.removeItem(sessionKey(learner.id));
      navigate('/ilerleme');
    } catch (error) {
      setNotice(readError(error));
    } finally {
      setEnding(false);
    }
  }

  if (profileLoading || (!learner && !bootError)) {
    return (
      <div className="page">
        <LoadingBlock label="Pusulan hazırlanıyor…" />
      </div>
    );
  }

  if (!learner) return null;

  if (booting) {
    return (
      <div className="page game-page">
        <div className="game-boot">
          <LoadingBlock label="Harita, görevler ve Pusula AI hazırlanıyor…" />
          <div className="game-boot__map" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
        </div>
      </div>
    );
  }

  if (bootError || !sessionId || !session) {
    return (
      <div className="page game-page">
        <ErrorNotice
          message={bootError ?? 'Oyun oturumu başlatılamadı.'}
          onRetry={() => setBootNonce((value) => value + 1)}
        />
      </div>
    );
  }

  const difficulty = displayTask?.difficulty ?? session.difficulty;
  const categoryInfo = displayTask
    ? CATEGORY_META[displayTask.category]
    : category
      ? CATEGORY_META[category]
      : null;
  const modeInfo = MODE_META[mode];
  const continueLabel =
    mode === 'drag_drop'
      ? allPuzzlesComplete
        ? 'Yeni bulmaca turu'
        : 'Sıradaki karta geç'
      : 'Sonraki görev';

  return (
    <div className="page game-page">
      <header className="game-header">
        <div>
          <p className="eyebrow">
            <span aria-hidden="true">🧭</span> Uyarlanmış keşif turu
          </p>
          <h1>Haritada izini bul.</h1>
          <p className="game-header__lead">
            {session.difficulty_label} düzeyi · {formatNumber(session.total_xp)} XP · En iyi seri{' '}
            {session.max_streak}
          </p>
        </div>
        <div className="session-stats" aria-label="Oturum istatistikleri">
          <span className="session-stat">
            <span aria-hidden="true">⚡</span>
            <strong>{formatNumber(session.session_xp)}</strong>
            <small>tur XP</small>
          </span>
          <span className="session-stat">
            <span aria-hidden="true">🔥</span>
            <strong>{session.streak}</strong>
            <small>seri</small>
          </span>
          <span className="session-stat">
            <span aria-hidden="true">🎯</span>
            <strong>{session.accuracy}%</strong>
            <small>isabet</small>
          </span>
          <button
            type="button"
            className="button button--small button--ghost"
            onClick={() => void handleEndSession()}
            disabled={ending}
          >
            {ending ? 'Bitiriliyor…' : 'Oturumu bitir'}
          </button>
        </div>
      </header>

      {notice ? (
        <div className="notice notice--danger" role="alert">
          <span aria-hidden="true">⚠️</span>
          <p>{notice}</p>
          <button
            type="button"
            className="icon-button icon-button--subtle"
            aria-label="Uyarıyı kapat"
            onClick={() => setNotice(null)}
          >
            ✕
          </button>
        </div>
      ) : null}

      <div className="game-layout">
        <div className="game-board">
          <div className="game-controls">
            <div className="segmented" role="group" aria-label="Oyun modu">
              {MODES.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={`segmented__button${mode === item ? ' is-active' : ''}`}
                  aria-pressed={mode === item}
                  disabled={contentLoading || submitting}
                  onClick={() => void changeMode(item)}
                >
                  <span aria-hidden="true">{MODE_META[item].icon}</span>
                  {MODE_META[item].short}
                </button>
              ))}
            </div>
            <label className="select-field">
              <span>Odak</span>
              <select
                className="input input--compact"
                value={category ?? ''}
                disabled={contentLoading || submitting}
                onChange={(event) => {
                  const value = event.target.value;
                  void changeCategory(value ? (value as CategoryKey) : null);
                }}
              >
                <option value="">Otomatik · uyarlanır</option>
                {CATEGORIES.map((item) => (
                  <option key={item} value={item}>
                    {CATEGORY_META[item].label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className={`prompt-card${contentLoading ? ' is-loading' : ''}`} aria-live="polite">
            <div className="prompt-card__meta">
              <span className="chip chip--mode">
                <span aria-hidden="true">{modeInfo.icon}</span> {modeInfo.label}
              </span>
              {categoryInfo ? (
                <span className="chip">
                  <span aria-hidden="true">{categoryInfo.icon}</span> {categoryInfo.label}
                </span>
              ) : null}
              <span className="chip">🎚️ {displayTask?.difficulty_label ?? session.difficulty_label}</span>
            </div>

            {mode === 'drag_drop' ? (
              <div className="drag-prompt">
                <p className="prompt-card__label">
                  {activePuzzleTask
                    ? 'Seçili kartın görevi'
                    : feedback?.is_correct
                      ? 'Yerleşen kart'
                      : allPuzzlesComplete
                        ? 'Tur tamamlandı'
                        : 'Yeni bir kart seç'}
                </p>
                <h2>
                  {displayTask?.piece
                    ? `“${displayTask.piece.name}” kartını yerleştir`
                    : allPuzzlesComplete
                      ? 'Tüm kartlar yerini buldu!'
                      : 'İl kartını seç, sınırı işaretle.'}
                </h2>
                <p>
                  {displayTask?.prompt ??
                    'Soldaki kartlardan birini seç veya doğrudan haritadaki doğru sınıra sürükle.'}
                </p>
              </div>
            ) : (
              <>
                <p className="prompt-card__label">
                  <span aria-hidden="true">🔎</span> İpucunu oku, doğru ili haritada işaretle
                </p>
                <h2>{displayTask?.prompt ?? 'Yeni görev hazırlanıyor…'}</h2>
              </>
            )}

            {displayTask?.clue_chips.length ? (
              <div className="clue-chips" aria-label="Görev ipucu etiketleri">
                {displayTask.clue_chips.map((clue) => (
                  <span key={clue} className="chip chip--soft">
                    {clue}
                  </span>
                ))}
              </div>
            ) : null}
            {displayTask?.adaptation_note ? (
              <p className="prompt-card__adaptation">
                <span aria-hidden="true">✨</span> {displayTask.adaptation_note}
              </p>
            ) : null}
            {contentLoading ? (
              <div className="prompt-card__loading">
                <span className="spinner" aria-hidden="true" /> Yeni görev hazırlanıyor…
              </div>
            ) : null}
          </div>

          {mode === 'drag_drop' ? (
            <PuzzleTray
              tasks={puzzleTasks}
              results={results}
              activeTaskId={activeTaskId}
              onSelect={selectPuzzleTask}
              disabled={contentLoading || submitting}
            />
          ) : null}

          <div className="map-card">
            <TurkeyMap
              layer={layer}
              showLabels={showLabels}
              onLayerChange={setLayer}
              onLabelsChange={setShowLabels}
              onProvinceClick={handleProvinceClick}
              onProvinceDrop={handleProvinceDrop}
              statusByPlate={statusByPlate}
              revealLabels={revealLabels}
            />
            <div className="map-card__legend">
              <MapLegend layer={layer} />
            </div>
          </div>

          <ProvincePicker
            onSelect={handleProvinceClick}
            disabled={booting || contentLoading || submitting}
            activeName={activePuzzleTask?.piece?.name ?? null}
          />

          {feedback && displayTask ? (
            <div ref={feedbackRef} className="game-feedback-slot">
              <GameFeedback
                result={feedback}
                task={displayTask}
                onContinue={handleContinue}
                continueLabel={continueLabel}
                onAskHint={scrollToAi}
              />
            </div>
          ) : (
            <div className="game-tip">
              <span aria-hidden="true">💡</span>
              <div>
                <strong>İpucu</strong>
                <p>
                  {mode === 'city_finder'
                    ? 'Hedef ilin adı gizli. Önce bölgeyi, sonra komşu sınırları, en son kıyı ve yükseltiyi karşılaştır. Takıldığında Pusula AI’dan yön ipucu iste.'
                    : 'Kartı haritaya sürükleyebilir veya önce karta dokunup sonra sınırı seçebilirsin. Yanlış sınırda yön ve mesafe geri bildirimi gelir.'}
                </p>
              </div>
            </div>
          )}
        </div>

        <aside className="game-sidebar">
          <section className="side-card side-card--progress" aria-labelledby="tur-bilgisi">
            <div className="side-card__heading">
              <div>
                <p className="eyebrow">Tur bilgisi</p>
                <h2 id="tur-bilgisi">Keşif özeti</h2>
              </div>
              <ProgressRing
                percent={session.level_progress}
                size={78}
                stroke={7}
                color="var(--color-orange)"
                label={`${session.level}`}
                sublabel="seviye"
              />
            </div>
            <dl className="mini-stats">
              <div>
                <dt>Zorluk</dt>
                <dd>{session.difficulty_label}</dd>
              </div>
              <div>
                <dt>Doğru</dt>
                <dd>
                  {session.correct}/{session.attempts}
                </dd>
              </div>
              <div>
                <dt>İpucu</dt>
                <dd>{session.hints_used}</dd>
              </div>
              <div>
                <dt>En iyi seri</dt>
                <dd>{session.max_streak}</dd>
              </div>
            </dl>
            {mode === 'drag_drop' ? (
              <div className="side-progress">
                <div className="side-progress__label">
                  <span>Bulmaca turu</span>
                  <strong>
                    {puzzleTasks.filter((item) => results[item.id]?.is_correct).length}/
                    {puzzleTasks.length}
                  </strong>
                </div>
                <div className="progress-bar" aria-hidden="true">
                  <span
                    style={{
                      width: `${
                        puzzleTasks.length
                          ? (puzzleTasks.filter((item) => results[item.id]?.is_correct).length /
                              puzzleTasks.length) *
                            100
                          : 0
                      }%`,
                    }}
                  />
                </div>
              </div>
            ) : null}
            <p className="side-card__note">
              Zorluk {difficulty}. düzey. {difficulty >= 3 ? 'Dilsiz harita seni bekliyor.' : 'Katmanları değiştirerek konumu doğrula.'}
            </p>
          </section>

          <div id="pusula-ai" ref={aiPanelRef}>
            <AICompanion
              sessionId={sessionId}
              task={aiTask}
              selectedPlate={aiSelectedPlate}
              completed={aiCompleted}
              onHintUsed={handleHintUsed}
            />
          </div>

          <section className="side-card side-card--tips" aria-labelledby="oyun-ipuclari">
            <p className="eyebrow">Harita okuma</p>
            <h2 id="oyun-ipuclari">Küçük pusula notları</h2>
            <ul className="tip-list">
              <li>
                <span aria-hidden="true">🧭</span> Kuzey yukarıdadır; “kuzeydoğu” hem kuzey hem
                doğu demektir.
              </li>
              <li>
                <span aria-hidden="true">🌊</span> Kıyı illeri denize bakan sınırlarıyla ayırt
                edilir.
              </li>
              <li>
                <span aria-hidden="true">⛰️</span> Fiziki katmanda koyu renkler yüksek alanları
                gösterir.
              </li>
              <li>
                <span aria-hidden="true">🔍</span> Küçük illerin adları yakınlaştırınca görünür.
              </li>
            </ul>
          </section>
        </aside>
      </div>

      {toast ? (
        <div className="toast" role="status">
          <span aria-hidden="true">🧭</span> {toast}
        </div>
      ) : null}
    </div>
  );
}
