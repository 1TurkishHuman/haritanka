import type {
  AIResponse,
  AIIntent,
  AnswerRequest,
  AnswerResult,
  AttemptHistory,
  CategoryKey,
  GameMeta,
  GameMode,
  Learner,
  LearnerCreate,
  ProgressDashboard,
  ProvinceDetail,
  ProvinceOption,
  PuzzleRound,
  SessionEnd,
  SessionStart,
  SessionSummary,
  TaskEnvelope,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '');

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

interface RequestOptions extends RequestInit {
  timeoutMs?: number;
}

function validationDetail(value: unknown): string | null {
  if (!Array.isArray(value)) return null;
  const messages = value
    .map((item) => {
      if (item && typeof item === 'object' && 'msg' in item) {
        const message = String((item as { msg: unknown }).msg);
        return message.replace(/^Value error,\s*/i, '');
      }
      return null;
    })
    .filter((message): message is string => Boolean(message));
  return messages.length ? messages.join(' ') : null;
}

function errorDetail(payload: unknown, fallback: string): string {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    const validation = validationDetail(detail);
    if (validation) return validation;
  }
  return fallback;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { timeoutMs = 30_000, headers, body, ...rest } = options;
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...rest,
      body,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...headers,
      },
    });

    const contentType = response.headers.get('content-type') || '';
    const payload: unknown = contentType.includes('application/json')
      ? await response.json()
      : await response.text();

    if (!response.ok) {
      throw new ApiError(
        response.status,
        errorDetail(
          payload,
          response.status === 429
            ? 'Çok hızlı ilerledin. Kısa bir mola verip yeniden dene.'
            : 'İstek tamamlanamadı. Lütfen yeniden dene.',
        ),
      );
    }
    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(
        0,
        'Sunucu yanıt vermedi. Bağlantını kontrol edip yeniden dene.',
      );
    }
    throw new ApiError(
      0,
      'Coğrafya sunucusuna ulaşılamadı. İnternet bağlantını ve sunucunun çalıştığını kontrol et.',
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

function jsonBody(value: unknown): string {
  return JSON.stringify(value);
}

export const api = {
  health: () => request<import('../types').Health>('/health'),

  meta: () => request<GameMeta>('/game/meta'),

  createLearner: (payload: LearnerCreate) =>
    request<Learner>('/users/', {
      method: 'POST',
      body: jsonBody(payload),
    }),

  getLearner: (learnerId: string) => request<Learner>(`/users/${learnerId}`),

  dashboard: (learnerId: string) =>
    request<ProgressDashboard>(`/users/${learnerId}/dashboard`),

  attempts: (
    learnerId: string,
    params: {
      limit?: number;
      offset?: number;
      mode?: GameMode | null;
      category?: CategoryKey | null;
    } = {},
  ) => {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set('limit', String(params.limit));
    if (params.offset !== undefined) query.set('offset', String(params.offset));
    if (params.mode) query.set('mode', params.mode);
    if (params.category) query.set('category', params.category);
    const suffix = query.size ? `?${query.toString()}` : '';
    return request<AttemptHistory>(`/users/${learnerId}/attempts${suffix}`);
  },

  provinces: () => request<ProvinceOption[]>('/game/provinces'),

  province: (plateCode: number) =>
    request<ProvinceDetail>(`/game/provinces/${plateCode}`),

  createSession: (
    learnerId: string,
    preferredMode: GameMode | null,
    preferredCategory: CategoryKey | null,
  ) =>
    request<SessionStart>('/game/sessions', {
      method: 'POST',
      body: jsonBody({
        learner_id: learnerId,
        preferred_mode: preferredMode,
        preferred_category: preferredCategory,
      }),
    }),

  getSession: (sessionId: string) => request<SessionStart>(`/game/sessions/${sessionId}`),

  updatePreferences: (
    sessionId: string,
    preferredMode: GameMode | null,
    preferredCategory: CategoryKey | null,
  ) =>
    request<SessionSummary>(`/game/sessions/${sessionId}/preferences`, {
      method: 'PATCH',
      body: jsonBody({
        preferred_mode: preferredMode,
        preferred_category: preferredCategory,
      }),
    }),

  nextTask: (
    sessionId: string,
    mode: GameMode | null,
    category: CategoryKey | null,
  ) =>
    request<TaskEnvelope>(`/game/sessions/${sessionId}/next`, {
      method: 'POST',
      body: jsonBody({ mode, category }),
    }),

  puzzleRound: (sessionId: string, category: CategoryKey | null, count = 5) =>
    request<PuzzleRound>(`/game/sessions/${sessionId}/puzzle-round`, {
      method: 'POST',
      body: jsonBody({ count, category }),
    }),

  answer: (sessionId: string, payload: AnswerRequest) =>
    request<AnswerResult>(`/game/sessions/${sessionId}/answer`, {
      method: 'POST',
      body: jsonBody(payload),
    }),

  endSession: (sessionId: string) =>
    request<SessionEnd>(`/game/sessions/${sessionId}/end`, {
      method: 'POST',
    }),

  hint: (
    sessionId: string,
    payload: {
      task_id: string;
      intent: AIIntent;
      question?: string | null;
      selected_plate?: number | null;
      hints_used?: number;
    },
  ) =>
    request<AIResponse>(`/ai/sessions/${sessionId}/hint`, {
      method: 'POST',
      body: jsonBody(payload),
      timeoutMs: 65_000,
    }),
};
