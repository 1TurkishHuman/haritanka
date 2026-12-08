import { useEffect, useRef } from 'react';
import {
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { OnboardingDialog } from './components/OnboardingDialog';
import { LearnerProvider, useLearner } from './context/LearnerContext';
import { usePageTitle } from './hooks/usePageTitle';
import { AtlasPage } from './pages/AtlasPage';
import { DashboardPage } from './pages/DashboardPage';
import { GamePage } from './pages/GamePage';

function InitialEntry() {
  const { learner, loading, openOnboarding } = useLearner();
  const initialized = useRef(false);
  useEffect(() => {
    if (loading || initialized.current) return;
    initialized.current = true;
    if (!learner) openOnboarding();
  }, [loading, learner, openOnboarding]);
  return null;
}

function ScrollToTop() {
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return null;
}

function NotFoundPage() {
  usePageTitle('Sayfa bulunamadı');

  return (
    <div className="page not-found">
      <span className="not-found__compass" aria-hidden="true">
        🧭
      </span>
      <p className="eyebrow">Kaybolduk gibi görünüyor</p>
      <h1>Bu patika haritada yok.</h1>
      <p>
        Aradığın sayfa taşınmış veya hiç var olmamış olabilir. Keşfe atlas üzerinden devam edebilirsin.
      </p>
      <div className="not-found__actions">
        <Link to="/atlas" className="button button--primary">
          Atlası aç
        </Link>
      </div>
    </div>
  );
}

export function App() {
  return (
    <LearnerProvider>
      <ScrollToTop />
      <InitialEntry />
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/atlas" replace />} />
          <Route path="oyun" element={<GamePage />} />
          <Route path="atlas" element={<AtlasPage />} />
          <Route path="ilerleme" element={<DashboardPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
      <OnboardingDialog />
    </LearnerProvider>
  );
}
