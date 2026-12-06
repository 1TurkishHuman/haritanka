import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useLearner } from '../context/LearnerContext';
import { Brand } from './Logo';
import { knowledgeLevelLabel } from '../utils/format';

const NAV_ITEMS = [
  { to: '/', label: 'Keşif', icon: '🏠', end: true },
  { to: '/oyun', label: 'Oyna', icon: '🧭', end: false },
  { to: '/atlas', label: 'Atlas', icon: '🗺️', end: false },
  { to: '/ilerleme', label: 'İlerleme', icon: '📈', end: false },
];

export function AppShell() {
  const { learner, loading, syncError, openOnboarding, logout } = useLearner();
  const navigate = useNavigate();

  function handleLeave() {
    const confirmed = window.confirm(
      'Bu cihazdaki profilden çıkılacak. Yeni bir profil oluşturabilirsin. Devam edilsin mi?',
    );
    if (!confirmed) return;
    logout();
    navigate('/');
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#ana-icerik">
        İçeriğe geç
      </a>

      <header className="site-header">
        <div className="site-header__inner">
          <NavLink to="/" className="site-header__brand">
            <Brand />
            <span className="sr-only">Ana sayfa</span>
          </NavLink>

          <nav className="primary-nav" aria-label="Ana menü">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) => `primary-nav__link${isActive ? ' is-active' : ''}`}
              >
                <span aria-hidden="true">{item.icon}</span>
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="site-header__account">
            {loading ? (
              <span className="profile-chip profile-chip--loading" aria-hidden="true" />
            ) : learner ? (
              <details className="profile-menu">
                <summary className="profile-chip">
                  <span className="profile-chip__avatar" aria-hidden="true">
                    {learner.avatar}
                  </span>
                  <span className="profile-chip__text">
                    <strong>{learner.display_name}</strong>
                    <span>
                      {knowledgeLevelLabel(learner.knowledge_level)} · {learner.level}. seviye
                    </span>
                  </span>
                  <span className="profile-chip__chevron" aria-hidden="true">
                    ▾
                  </span>
                </summary>
                <div className="profile-menu__panel">
                  <p className="profile-menu__xp">
                    <span aria-hidden="true">⚡</span> {learner.total_xp} XP
                    <span className="profile-menu__streak">
                      <span aria-hidden="true">🔥</span> {learner.current_streak} seri
                    </span>
                  </p>
                  <NavLink to="/ilerleme" className="profile-menu__item">
                    İlerleme panom
                  </NavLink>
                  <button type="button" className="profile-menu__item" onClick={openOnboarding}>
                    Yeni profil oluştur
                  </button>
                  <button
                    type="button"
                    className="profile-menu__item profile-menu__item--danger"
                    onClick={handleLeave}
                  >
                    Bu cihazdan çık
                  </button>
                </div>
              </details>
            ) : (
              <button type="button" className="button button--small button--primary" onClick={openOnboarding}>
                Profil oluştur
              </button>
            )}
          </div>
        </div>
      </header>

      {syncError ? (
        <div className="offline-banner" role="status">
          <span aria-hidden="true">📡</span> {syncError}
        </div>
      ) : null}

      <main id="ana-icerik" className="app-main">
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="site-footer__inner">
          <div>
            <strong>HARİTANKA.</strong>
            <p><strong>Yapay zekâ destekli harita öğrenme oyunu.</strong></p>
          </div>
          <p className="site-footer__note">
            · by <strong>1TurkishHuman.</strong> 
          </p>
        </div>
      </footer>

      <nav className="mobile-nav" aria-label="Mobil menü">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) => `mobile-nav__link${isActive ? ' is-active' : ''}`}
          >
            <span aria-hidden="true">{item.icon}</span>
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
