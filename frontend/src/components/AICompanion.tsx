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
    return `“${task.piece?.name ?? 'İl'}” kartının yerini mi arıyorsun? Bölge, komşuluk ve kıyı ipuçlarıyla yönlendirebilirim. Cevabı doğrudan söylemem.`;
  }
  return 'Takıldığın yerde buradayım. Bölge, yön, komşuluk veya ekonomi ipucu isteyebilirsin. Hedef ilin adını söylemem.';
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
          : 'Pusula AI şu anda yanıt veremedi. Yeniden deneyebilirsin.';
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
    ? [
        { label: 'Cevabı açıkla', intent: 'explain' as const, prompt: 'Doğru cevabı ve nedenini açıklar mısın?' },
        { label: 'Komşuları özetle', intent: 'question' as const, prompt: 'Bu ilin komşularını ve yönlerini özetler misin?' },
      ]
    : [
        { label: 'İpucu ver', intent: 'hint' as const, prompt: '' },
        { label: 'Komşuluk ipucu', intent: 'question' as const, prompt: 'Bana bir komşuluk ve yön ipucu ver.' },
        { label: 'Ekonomi ipucu', intent: 'question' as const, prompt: 'Ekonomik ipucunu biraz daha açar mısın?' },
        { label: 'Harita okuma', intent: 'question' as const, prompt: 'Haritada hangi katmana ve yöne bakmalıyım?' },
      ];

  return (
    <section className="ai-panel" aria-labelledby="ai-panel-title">
      <header className="ai-panel__header">
        <div className="ai-avatar" aria-hidden="true">
          <span>🧭</span>
          <span className="ai-avatar__spark">✦</span>
        </div>
        <div>
          <h2 id="ai-panel-title">Pusula AI</h2>
          <p>Doğrulanmış coğrafya kartlarından ipucu verir.</p>
        </div>
        <span className="ai-shield" title="Hedef ilin adı doğru cevaptan önce gizlenir">
          <span aria-hidden="true">🛡️</span> {completed ? 'Cevap açıldı' : 'Gizli hedef'}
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
                    <span aria-hidden="true">📚</span> {message.sources.length} doğrulanmış kaynak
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
                      <span aria-hidden="true">✨</span> Dil modeli · {message.model ?? 'Pusula AI'}
                    </>
                  ) : (
                    <>
                      <span aria-hidden="true">📖</span> Yerel RAG · deterministik yanıt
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
            <div className="ai-typing" aria-label="Pusula AI yanıt hazırlıyor">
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
          Pusula AI'ya soru yaz
        </label>
        <input
          id={inputId}
          className="input ai-composer__input"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={task ? 'Örn. Hangi yöne bakmalıyım?' : 'Önce bir görev aç…'}
          maxLength={500}
          disabled={!task || loading}
        />
        <button
          type="submit"
          className="icon-button ai-composer__send"
          disabled={!task || loading || !question.trim()}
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
          <span aria-hidden="true">🔒</span> Cevap doğrulaması oyun motorunda yapılır; AI yalnızca
          yönlendirir.
        </p>
      )}
    </section>
  );
}
