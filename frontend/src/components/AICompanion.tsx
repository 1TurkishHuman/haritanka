import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { ApiError, api } from '../api/client';
import type { AIResponse, AISource, GameTask } from '../types';
import { CATEGORY_META } from '../utils/format';

interface ChatMessage {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  sources?: AISource[];
  provider?: string;
  model?: string | null;
  safe?: boolean;
  latencyMs?: number;
  error?: boolean;
}

interface AICompanionProps {
  sessionId: string | null;
  task: GameTask | null;
  selectedPlate: number | null;
  completed: boolean;
  onHintUsed: (taskId: string) => void;
}

function greeting(task: GameTask | null, completed: boolean): string {
  if (!task) {
    return 'Bir görev seçildiğinde buradayım. Haritadaki konumu birlikte inceleyebiliriz.';
  }
  if (completed) {
    return 'Görevi tamamladın! İstersen doğru cevabın nedenini, komşularını veya ekonomik önemini açıklayayım.';
  }
  if (task.mode === 'drag_drop') {
    return `“${task.piece?.name ?? 'İl'}” kartının yerini mi arıyorsun? Bölge, komşuluk ve kıyı ipuçlarıyla yönlendirebilirim. Konumu birlikte adım adım daraltalım.`;
  }
  return 'Takıldığın yerde buradayım. Bölge, yön, komşuluk veya ekonomi ipucu isteyebilirsin. Önce bölge, sonra komşuluk ve yön ipuçlarıyla ilerleyelim.';
}

function makeId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function AICompanion({
  sessionId,
  task,
  selectedPlate,
  completed,
  onHintUsed,
}: AICompanionProps) {
  const inputId = useId();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMessages([
      {
        id: makeId(),
        role: 'assistant',
        content: greeting(task, completed),
        provider: 'system',
      },
    ]);
    setQuestion('');
    setError(null);
    setLoading(false);
  }, [task?.id, completed]);

  useEffect(() => {
    const container = messagesRef.current;
    if (!container) return;
    container.scrollTo({ top: container.scrollHeight, behavior: 'smooth' });
  }, [messages, loading]);

  async function sendRequest(intent: 'hint' | 'question' | 'explain', prompt?: string) {
    if (!sessionId || !task || loading) return;
    const trimmed = prompt?.trim() ?? '';
    setError(null);
    setLoading(true);

    if (trimmed) {
      setMessages((current) => [
        ...current,
        { id: makeId(), role: 'user', content: trimmed },
      ]);
    } else {
      setMessages((current) => [
        ...current,
        {
          id: makeId(),
          role: 'user',
          content: intent === 'explain' ? 'Cevabı açıklar mısın?' : 'Bana bir ipucu ver.',
        },
      ]);
    }

    try {
      const response: AIResponse = await api.hint(sessionId, {
        task_id: task.id,
        intent,
        question: trimmed || null,
        selected_plate: selectedPlate,
        hints_used: task.hints_used,
      });
      setMessages((current) => [
        ...current,
        {
          id: makeId(),
          role: 'assistant',
          content: response.answer,
          sources: response.sources,
          provider: response.provider,
          model: response.model,
          safe: response.safe,
          latencyMs: response.latency_ms,
        },
      ]);
      if (response.hint_used) onHintUsed(task.id);
    } catch (caught) {
      const message =
        caught instanceof ApiError
          ? caught.detail
          : 'Rehber Anka şu anda yanıt veremedi. Yeniden deneyebilirsin.';
      setError(message);
      setMessages((current) => [
        ...current,
        {
          id: makeId(),
          role: 'assistant',
          content: message,
          error: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;
    setQuestion('');
    void sendRequest('question', trimmed);
  }

  const quickActions = completed
    ? [{ label: 'İli keşfet', intent: 'explain' as const, prompt: 'İli tanıtır mısın?' }]
    : [{ label: 'Yeni ipucu al', intent: 'hint' as const, prompt: '' }];

  return (
    <section className="ai-panel" aria-labelledby="ai-panel-title">
      <header className="ai-panel__header">
        <div className="ai-avatar" aria-hidden="true">
          <span>🧭</span>
          <span className="ai-avatar__spark">✦</span>
        </div>
        <div>
          <h2 id="ai-panel-title">Rehber Anka</h2>
          <p>Demo · Yerel, kademeli ipuçları</p>
        </div>
        <span className="ai-shield" title="Görevin tamamlanma durumu">
          <span aria-hidden="true">🛡️</span> {completed ? 'Tamamlandı' : 'Keşif sürüyor'}
        </span>
      </header>

      <div className="ai-messages" ref={messagesRef} aria-live="polite">
        {messages.map((message) => (
          <div
            key={message.id}
            className={`ai-message ai-message--${message.role}${message.error ? ' ai-message--error' : ''}`}
          >
            {message.role === 'assistant' ? (
              <span className="ai-message__badge" aria-hidden="true">
                {message.error ? '⚠️' : '🧭'}
              </span>
            ) : null}
            <div className="ai-message__body">
              <p className="ai-message__text">{message.content}</p>
              {message.sources && message.sources.length > 0 ? (
                <details className="ai-sources">
                  <summary>
                    <span aria-hidden="true">📚</span> {message.sources.length} bilgi kartı
                  </summary>
                  <ul>
                    {message.sources.map((source, index) => (
                      <li key={`${source.title}-${index}`}>
                        <span
                          className="ai-source__dot"
                          style={{ background: CATEGORY_META[source.category]?.color ?? 'var(--color-teal)' }}
                          aria-hidden="true"
                        />
                        <div>
                          <strong>{source.title}</strong>
                          <p>{source.snippet}</p>
                        </div>
                      </li>
                    ))}
                  </ul>
                </details>
              ) : null}
              {message.role === 'assistant' && message.provider && message.provider !== 'system' ? (
                <p className="ai-message__meta">
                  {message.provider === 'openai-compatible' ? (
                    <>
                      <span aria-hidden="true">✨</span> Dil modeli · {message.model ?? 'Rehber Anka'}
                    </>
                  ) : (
                    <>
                      <span aria-hidden="true">📖</span> Yerel kural tabanlı yanıt
                    </>
                  )}
                  {typeof message.latencyMs === 'number' ? ` · ${message.latencyMs} ms` : ''}
                  {message.safe === false ? ' · güvenlik filtresi' : ''}
                </p>
              ) : null}
            </div>
          </div>
        ))}

        {loading ? (
          <div className="ai-message ai-message--assistant">
            <span className="ai-message__badge" aria-hidden="true">
              🧭
            </span>
            <div className="ai-typing" aria-label="Rehber Anka yanıt hazırlıyor">
              <span />
              <span />
              <span />
            </div>
          </div>
        ) : null}
      </div>

      <div className="ai-quick-actions" aria-label="Hızlı sorular">
        {quickActions.map((action) => (
          <button
            key={action.label}
            type="button"
            className="chip-button"
            disabled={!task || loading}
            onClick={() => void sendRequest(action.intent, action.prompt)}
          >
            {action.label}
          </button>
        ))}
      </div>

      <form className="ai-composer" onSubmit={handleSubmit}>
        <label htmlFor={inputId} className="sr-only">
          Rehber Anka’ne soru yaz
        </label>
        <input
          id={inputId}
          className="input ai-composer__input"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Serbest soru özelliği yakında"
          maxLength={500}
          disabled
        />
        <button
          type="submit"
          className="icon-button ai-composer__send"
          disabled
          aria-label="Soruyu gönder"
        >
          ➤
        </button>
      </form>

      {error ? (
        <p className="ai-panel__error" role="alert">
          {error}
        </p>
      ) : (
        <p className="ai-panel__footer">
          <span aria-hidden="true">🔒</span> Cevap doğrulaması oyun motorunda yapılır. Dil modeli bağlantısı henüz etkin değil.
        </p>
      )}
    </section>
  );
}
