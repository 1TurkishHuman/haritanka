import { Link, useNavigate } from 'react-router-dom';
import { useLearner } from '../context/LearnerContext';
import { MiniTurkeyMap } from '../components/MiniTurkeyMap';
import { CATEGORY_META, MODE_META, formatNumber, knowledgeLevelLabel } from '../utils/format';
import type { CategoryKey, GameMode } from '../types';

export function HomePage() {
  const { learner, openOnboarding } = useLearner();
  const navigate = useNavigate();

  function startGame(mode?: GameMode, category?: CategoryKey) {
    if (!learner) {
      openOnboarding();
      return;
    }
    const params = new URLSearchParams();
    if (mode) params.set('mode', mode);
    if (category) params.set('category', category);
    navigate(`/oyun${params.size ? `?${params.toString()}` : ''}`);
  }

  return (
    <div className="page home-page">
      <section className="hero">
        <div className="hero__copy">
          <p className="eyebrow">
            <span aria-hidden="true">🧭</span> Coğrafya atölyesi
          </p>
          <h1>
            Türkiye’yi <span className="highlight highlight--teal">haritada</span> keşfet,
            ipuçlarıyla <span className="highlight highlight--orange">öğren</span>.
          </h1>
          <p className="hero__lead">
            81 ili tıkla-bul ve sürükle-bırak oyunlarıyla tanı. Pusula AI; bölge, yön, komşuluk ve
            ekonomi ipuçları verir, cevabı asla söylemez. Doğru cevabı harita sen bulursun.
          </p>

          {learner ? (
            <div className="welcome-strip">
              <span className="welcome-strip__avatar" aria-hidden="true">
                {learner.avatar}
              </span>
              <div>
                <strong>Tekrar hoş geldin, {learner.display_name}!</strong>
                <span>
                  {knowledgeLevelLabel(learner.knowledge_level)} · {learner.level}. seviye ·{' '}
                  {formatNumber(learner.total_xp)} XP
                  {learner.current_streak > 0 ? ` · 🔥 ${learner.current_streak} seri` : ''}
                </span>
              </div>
            </div>
          ) : null}

          <div className="hero__actions">
            <button
              type="button"
              className="button button--primary button--large"
              onClick={() => startGame('city_finder')}
            >
              {learner ? 'Keşfe devam et' : 'Pusulanı oluştur'} <span aria-hidden="true">→</span>
            </button>
            <Link to="/atlas" className="button button--secondary button--large">
              <span aria-hidden="true">🗺️</span> Atlası aç
            </Link>
          </div>

          <dl className="hero__stats">
            <div>
              <dt>81</dt>
              <dd>il ve sınır</dd>
            </div>
            <div>
              <dt>7</dt>
              <dd>coğrafi bölge</dd>
            </div>
            <div>
              <dt>3</dt>
              <dd>öğrenme alanı</dd>
            </div>
          </dl>
        </div>

        <div className="hero__visual">
          <div className="hero-map-card">
            <div className="hero-map-card__topbar">
              <span className="status-dot" />
              <span>Keşif haritası açık</span>
              <span className="hero-map-card__badge">Pusula AI</span>
            </div>
            <MiniTurkeyMap className="hero-map" />
            <div className="hero-map-card__caption">
              <span aria-hidden="true">💡</span>
              “Mermer ocakları, termal kaynaklar ve et ürünleriyle ünlü; denize kıyısı olmayan
              bir İç Batı Anadolu ili…”
            </div>
          </div>
          <div className="floating-card floating-card--hint">
            <span aria-hidden="true">🛡️</span>
            <div>
              <strong>Hedef gizli</strong>
              <small>AI cevabı söylemez</small>
            </div>
          </div>
          <div className="floating-card floating-card--xp">
            <span aria-hidden="true">⚡</span>
            <div>
              <strong>+12 XP</strong>
              <small>doğru keşif</small>
            </div>
          </div>
          <div className="floating-card floating-card--streak">
            <span aria-hidden="true">🔥</span>
            <div>
              <strong>5’li seri</strong>
              <small>rozet yolunda</small>
            </div>
          </div>
        </div>
      </section>

      <section className="section" aria-labelledby="nasil-baslik">
        <div className="section-heading">
          <p className="eyebrow">Üç adımda keşif</p>
          <h2 id="nasil-baslik">Oku, bul, öğrendiğini pekiştir.</h2>
          <p>Her turda zorluk ve içerik, cevaplarına göre yeniden ayarlanır.</p>
        </div>
        <div className="steps-grid">
          <article className="step-card">
            <span className="step-card__number">1</span>
            <span className="step-card__icon" aria-hidden="true">
              🔎
            </span>
            <h3>İpucunu incele</h3>
            <p>Bölge, yön, komşuluk, yükselti veya ekonomi ipucu gelir. Cevap adı gizlidir.</p>
          </article>
          <article className="step-card">
            <span className="step-card__number">2</span>
            <span className="step-card__icon" aria-hidden="true">
              🗺️
            </span>
            <h3>Haritada işaretle</h3>
            <p>Yakınlaştır, katman değiştir ve sınırları karşılaştır. Yanlışta yön ve mesafe geri bildirimi al.</p>
          </article>
          <article className="step-card">
            <span className="step-card__number">3</span>
            <span className="step-card__icon" aria-hidden="true">
              🧭
            </span>
            <h3>Pusula AI’dan yardım al</h3>
            <p>Takıldığında doğrulanmış kaynaklardan ipucu iste. Cevap doğrulamasını her zaman oyun motoru yapar.</p>
          </article>
        </div>
      </section>

      <section className="section" aria-labelledby="modlar-baslik">
        <div className="section-heading">
          <p className="eyebrow">İki oyun modu</p>
          <h2 id="modlar-baslik">Haritayı iki farklı biçimde çalış.</h2>
        </div>
        <div className="mode-grid">
          {(Object.keys(MODE_META) as GameMode[]).map((mode) => {
            const meta = MODE_META[mode];
            return (
              <button
                key={mode}
                type="button"
                className={`mode-card mode-card--${mode}`}
                onClick={() => startGame(mode)}
              >
                <span className="mode-card__icon" aria-hidden="true">
                  {meta.icon}
                </span>
                <span className="mode-card__text">
                  <span className="eyebrow">Oyun modu</span>
                  <strong>{meta.label}</strong>
                  <span>{meta.description}</span>
                </span>
                <span className="mode-card__arrow" aria-hidden="true">
                  →
                </span>
              </button>
            );
          })}
        </div>
      </section>

      <section className="section" aria-labelledby="alanlar-baslik">
        <div className="section-heading">
          <p className="eyebrow">Üç öğrenme alanı</p>
          <h2 id="alanlar-baslik">Sorular yalnızca konum sormaz.</h2>
          <p>Harita okuma, yön-komşuluk ve turizm-ekonomi becerileri birlikte gelişir.</p>
        </div>
        <div className="category-grid">
          {(Object.keys(CATEGORY_META) as CategoryKey[]).map((category) => {
            const meta = CATEGORY_META[category];
            return (
              <article key={category} className="category-card">
                <span className="category-card__icon" style={{ background: `${meta.color}18`, color: meta.color }}>
                  {meta.icon}
                </span>
                <h3>{meta.label}</h3>
                <p>{meta.description}</p>
                <button
                  type="button"
                  className="text-button"
                  onClick={() => startGame('city_finder', category)}
                >
                  Bu alanda çalış <span aria-hidden="true">→</span>
                </button>
              </article>
            );
          })}
        </div>
      </section>

      <section className="trust-band" aria-labelledby="guven-baslik">
        <div className="trust-band__copy">
          <p className="eyebrow">Güvenli ve ölçülebilir</p>
          <h2 id="guven-baslik">Yapay zekâ rehberlik eder; notu oyun motoru verir.</h2>
          <p>
            Cevabın doğruluğu SVG il kimliği, plaka kodu, komşuluk grafiği ve koordinat mesafesiyle
            yüzde yüz deterministik hesaplanır. Dil modeli yalnızca doğrulanmış bilgi kartlarından
            ipucu üretir. Doğru cevaptan önce hedef ilin adı asla açıklanmaz.
          </p>
          <div className="trust-pills">
            <span className="trust-pill">✓ Deterministik doğrulama</span>
            <span className="trust-pill">✓ 81 il · 243 bilgi kartı</span>
            <span className="trust-pill">✓ Hedef adı gizli</span>
            <span className="trust-pill">✓ Reklamsız, sınıf odaklı</span>
          </div>
        </div>
        <div className="trust-band__diagram" aria-hidden="true">
          <div className="diagram-node diagram-node--student">
            <span>🧑‍🎓</span>
            <strong>Öğrenci</strong>
          </div>
          <div className="diagram-arrow">haritada seçer →</div>
          <div className="diagram-node diagram-node--engine">
            <span>⚙️</span>
            <strong>Kural motoru</strong>
          </div>
          <div className="diagram-arrow">← doğrulanmış geri bildirim</div>
          <div className="diagram-node diagram-node--ai">
            <span>🧭</span>
            <strong>Pusula AI</strong>
          </div>
        </div>
      </section>

      <section className="cta-band">
        <div>
          <p className="eyebrow">Sıradaki keşif senin</p>
          <h2>Pusulanı al, ilk ilini bul.</h2>
          <p>Profil oluşturmak 20 saniye sürer; takma ad kullanabilirsin.</p>
        </div>
        <button
          type="button"
          className="button button--primary button--large"
          onClick={() => (learner ? startGame('city_finder') : openOnboarding())}
        >
          {learner ? 'Yeni tura başla' : 'Ücretsiz başla'} <span aria-hidden="true">→</span>
        </button>
      </section>
    </div>
  );
}
