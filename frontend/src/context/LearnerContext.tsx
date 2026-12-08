import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { ApiError, api } from '../api/client';
import type { Learner, LearnerCreate, SessionSummary } from '../types';

const STORAGE_KEY = 'harita-pusulasi-learner-v2';
const SESSION_PREFIX = 'harita-pusulasi-session-v1:';

function readCachedLearner(): Learner | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const value = JSON.parse(raw) as Partial<Learner>;
    if (
      typeof value.id !== 'string' ||
      typeof value.display_name !== 'string' ||
      typeof value.knowledge_level !== 'number' ||
      !Number.isInteger(value.knowledge_level) ||
      value.knowledge_level < 1 ||
      value.knowledge_level > 4    ) {
      return null;
    }
    return {
      id: value.id,
      display_name: value.display_name,
      knowledge_level: value.knowledge_level,
      avatar: typeof value.avatar === 'string' ? value.avatar : '🧭',
      total_xp: Number(value.total_xp) || 0,
      current_streak: Number(value.current_streak) || 0,
      longest_streak: Number(value.longest_streak) || 0,
      level: Number(value.level) || 1,
      level_progress: Number(value.level_progress) || 0,
      xp_to_next_level: Number(value.xp_to_next_level) || 250,
      created_at: typeof value.created_at === 'string' ? value.created_at : '',
    };
  } catch {
    return null;
  }
}

interface LearnerContextValue {
  learner: Learner | null;
  loading: boolean;
  syncError: string | null;
  onboardingOpen: boolean;
  openOnboarding: () => void;
  closeOnboarding: () => void;
  login: (payload: LearnerCreate) => Promise<Learner>;
  logout: () => void;
  refresh: () => Promise<void>;
  applySession: (session: SessionSummary) => void;
}

const LearnerContext = createContext<LearnerContextValue | null>(null);

export function LearnerProvider({ children }: { children: ReactNode }) {
  const [learner, setLearner] = useState<Learner | null>(() => readCachedLearner());
  const [loading, setLoading] = useState(true);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [onboardingOpen, setOnboardingOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const cached = readCachedLearner();
    if (!cached) {
      setLoading(false);
      return;
    }

    api
      .getLearner(cached.id)
      .then((fresh) => {
        if (cancelled) return;
        setLearner(fresh);
        setSyncError(null);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 404) {
          window.localStorage.removeItem(STORAGE_KEY);
          setLearner(null);
          return;
        }
        // ag kesintisi
        setSyncError(
          'Sunucuya şu anda ulaşılamıyor. Profilin cihazında güvende; bağlantı gelince ilerlemen eşitlenecek.',
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!learner) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(learner));
    } catch {
    }
  }, [learner]);

  const login = useCallback(async (payload: LearnerCreate) => {
    const created = await api.createLearner(payload);
    setLearner(created);
    setSyncError(null);
    setOnboardingOpen(false);
    return created;
  }, []);

  const logout = useCallback(() => {
    window.localStorage.removeItem(STORAGE_KEY);
    setLearner(null);
    setSyncError(null);
    setOnboardingOpen(false);
    for (let index = window.sessionStorage.length - 1; index >= 0; index -= 1) {
      const key = window.sessionStorage.key(index);
      if (key?.startsWith(SESSION_PREFIX)) {
        window.sessionStorage.removeItem(key);
      }
    }
  }, []);

  const refresh = useCallback(async () => {
    if (!learner) return;
    try {
      const fresh = await api.getLearner(learner.id);
      setLearner(fresh);
      setSyncError(null);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        logout();
        return;
      }
      setSyncError(
        error instanceof Error
          ? error.message
          : 'Profil yenilenemedi. Bağlantını kontrol et.',
      );
    }
  }, [learner, logout]);

  const applySession = useCallback((session: SessionSummary) => {
    setLearner((current) => {
      if (!current) return current;
      return {
        ...current,
        total_xp: session.total_xp,
        current_streak: session.streak,
        level: session.level,
        level_progress: session.level_progress,
        xp_to_next_level: session.xp_to_next_level,
      };
    });
  }, []);

  const openOnboarding = useCallback(() => setOnboardingOpen(true), []);
  const closeOnboarding = useCallback(() => setOnboardingOpen(false), []);

  const value = useMemo<LearnerContextValue>(
    () => ({
      learner,
      loading,
      syncError,
      onboardingOpen,
      openOnboarding,
      closeOnboarding,
      login,
      logout,
      refresh,
      applySession,
    }),
    [learner, loading, syncError, onboardingOpen, openOnboarding, closeOnboarding, login, logout, refresh, applySession],
  );

  return <LearnerContext.Provider value={value}>{children}</LearnerContext.Provider>;
}

export function useLearner(): LearnerContextValue {
  const context = useContext(LearnerContext);
  if (!context) {
    throw new Error('useLearner yalnızca LearnerProvider içinde kullanılabilir.');
  }
  return context;
}

export { SESSION_PREFIX };
