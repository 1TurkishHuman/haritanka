import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { useLearner } from '../context/LearnerContext';
import { CompassMark } from './Logo';
import type { KnowledgeLevel } from '../types';

const AVATARS = [
  { icon: '🦊', label: 'Tilki' },
  { icon: '🦁', label: 'Aslan' },
  { icon: '🦉', label: 'Baykuş' },
  { icon: '🐼', label: 'Panda' },
  { icon: '🐝', label: 'Arı' },
  { icon: '🧭', label: 'Pusula' }, 
  { icon: '🌟', label: 'Yıldız' },
  { icon: '🚀', label: 'Roket' },
];
const KNOWLEDGE_LEVELS: {
  value: KnowledgeLevel;
  label: string;
  description: string;
}[] = [
  {
    value: 1,
    label: '🍀Yeni Kaşif',
    description: 'Yeni öğrenmeye başlıyorum.',
  },
  {
    value: 2,
    label: '🧭Gezgin',
    description: 'Bazı illerin yerini biliyorum.',
  },
  {
    value: 3,
    label: '🗺️Seyyah',
    description: 'Çoğu ili bulabiliyorum.',
  },
  {
    value: 4,
    label: '👑Piri Reis',
    description: '81 ile de hâkimim.',
  },
];

export function OnboardingDialog() {
  const { learner, onboardingOpen, closeOnboarding, login } = useLearner();
  const navigate = useNavigate();
  const dismiss = useCallback(() => {
    closeOnboarding();
    if (!learner) navigate('/atlas', { replace: true });
  }, [closeOnboarding, learner, navigate]);
  const titleId = useId();
  const descriptionId = useId();
  const inputRef = useRef<HTMLInputElement>(null);

  const [displayName, setDisplayName] = useState('');
  const [knowledgeLevel, setKnowledgeLevel] = useState<KnowledgeLevel>(1);
  const [avatar, setAvatar] = useState('🧭');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!onboardingOpen) return;
    setError(null);
    setSubmitting(false);
    const timer = window.setTimeout(() => inputRef.current?.focus(), 60);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      window.clearTimeout(timer);
      document.body.style.overflow = previousOverflow;
    };
  }, [onboardingOpen]);

  useEffect(() => {
    if (!onboardingOpen) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && !submitting) dismiss();
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onboardingOpen, submitting, dismiss]);

  useEffect(() => {
    if (!onboardingOpen) return;
    // mevcut profil duzenlenmez yenisi olusturulur
    setDisplayName('');
    setKnowledgeLevel(1);
    setAvatar('🧭');
  }, [onboardingOpen]);

  if (!onboardingOpen) return null;

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const cleaned = displayName.trim().replace(/\s+/g, ' ');
    if (cleaned.length < 2) {
      setError('Adın en az 2 harf olmalı.');
      inputRef.current?.focus();
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await login({ 
        display_name: cleaned, 
        knowledge_level: knowledgeLevel, 
        avatar });
      navigate('/atlas', { replace: true });
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.detail
          : 'Profil oluşturulamadı. Bağlantını kontrol edip yeniden dene.',
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) dismiss();
      }}
    >
      <section
        className="onboarding"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
      >
        <button
          type="button"
          className="icon-button onboarding__close"
          onClick={dismiss}
          disabled={submitting}
          aria-label="Profil penceresini kapat"
        >
          ✕
        </button>

        <div className="onboarding__intro">
          <CompassMark className="onboarding__logo" />
          <p className="eyebrow">Keşif kartını hazırla</p>
          <h2 id={titleId}>Pusulanı al, Türkiye’yi keşfet.</h2>
          <p id={descriptionId}>
            Sana uygun zorlukta ipuçları ve görevler hazırlayacağız. İlerlemen bu cihazdaki
            profilinde saklanır.
          </p>
        </div>

        <form className="onboarding__form" onSubmit={handleSubmit}>
          <label className="field">
            <span className="field__label">Adın veya takma adın</span>
            <input
              ref={inputRef}
              className="input"
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
              maxLength={32}
              minLength={2}
              autoComplete="nickname"
              placeholder="Örn. Pusula Kâşifi"
              required
            />
          </label>

          <fieldset className="field field--choice">
  <legend className="field__label">
    Türkiye haritasını ne kadar tanıyorsun?
  </legend>

  <div className="grade-options">
    {KNOWLEDGE_LEVELS.map((item) => (
      <label
        key={item.value}
        className={`grade-option${
          knowledgeLevel === item.value
            ? ' is-selected'
            : ''
        }`}
      >
        <input
          type="radio"
          name="knowledge_level"
          value={item.value}
          checked={knowledgeLevel === item.value}
          onChange={() => setKnowledgeLevel(item.value)}
        />

        <strong>{item.label}</strong>
        <span>{item.description}</span>
      </label>
    ))}
  </div>
</fieldset>

          <fieldset className="field field--choice">
            <legend className="field__label">Keşif simgen</legend>
            <div className="avatar-options">
              {AVATARS.map((item) => (
                <label
                  key={item.icon}
                  className={`avatar-option${avatar === item.icon ? ' is-selected' : ''}`}
                >
                  <input
                    type="radio"
                    name="avatar"
                    value={item.icon}
                    checked={avatar === item.icon}
                    onChange={() => setAvatar(item.icon)}
                  />
                  <span aria-hidden="true">{item.icon}</span>
                  <span className="sr-only">{item.label} simgesini seç</span>
                </label>
              ))}
            </div>
          </fieldset>

          {error ? (
            <p className="form-error" role="alert">
              {error}
            </p>
          ) : null}

          <div className="onboarding__actions">
            <button
              type="submit"
              className="button button--primary button--wide"
              disabled={submitting}
            >
              {submitting ? 'Pusula hazırlanıyor…' : 'Pusulamı oluştur'}
            </button>
            <button
              type="button"
              className="button button--ghost button--wide"
              onClick={dismiss}
              disabled={submitting}
            >
              Misafir olarak Atlası aç
            </button>
          </div>

          <p className="onboarding__privacy">
            <span aria-hidden="true">🔒</span> Takma ad kullanabilirsin. Gerçek adın veya
            iletişim bilgin istenmez.
          </p>
        </form>
      </section>
    </div>
  );
}
