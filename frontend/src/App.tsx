import { useEffect } from 'react';
import {
  Link,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { OnboardingDialog } from './components/OnboardingDialog';
import { LearnerProvider } from './context/LearnerContext';
import { usePageTitle } from './hooks/usePageTitle';
import { AtlasPage } from './pages/AtlasPage';
import { DashboardPage } from './pages/DashboardPage';
import { GamePage } from './pages/GamePage';
import { HomePage } from './pages/HomePage';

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
        Aradığın sayfa taşınmış veya hiç var olmamış olabilir. Keşfe ana sayfadan ya da
        atlas üzerinden devam edebilirsin.
      </p>
      <div className="not-found__actions">
        <Link to="/" className="button button--primary">
          Ana sayfaya dön
        </Link>
        <Link to="/atlas" className="button button--secondary">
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
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<HomePage />} />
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
