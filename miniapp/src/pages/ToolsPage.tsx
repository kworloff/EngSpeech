import { useRef, useState } from 'react'
import { useLang } from '../i18n/LangContext'
import { checkGrammar, improveText, translateImage, analyzeContent } from '../api/tools'
import type { GrammarResult, ImageTranslateResult, ImproveResult, ImageWord, ContentResult, ContentVocabItem } from '../api/tools'
import { addWord } from '../api/vocab'
import Dots from '../components/Dots'

type Tab = 'grammar' | 'improve' | 'picture' | 'content'

const STYLES = [
  { id: 'native',        label: 'Как носитель' },
  { id: 'formal',        label: 'Формально' },
  { id: 'conversational',label: 'Разговорно' },
  { id: 'simplified',    label: 'Проще' },
]

// ── Grammar tab ───────────────────────────────────────────────────────────────

function GrammarTab() {
  const [text, setText] = useState('')
  const [result, setResult] = useState<GrammarResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const { t } = useLang()

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2500)
  }

  async function handleCheck() {
    if (!text.trim() || loading) return
    setLoading(true)
    setResult(null)
    try {
      const r = await checkGrammar(text)
      setResult(r)
    } catch {
      showToast('Ошибка. Попробуй ещё раз.')
    } finally {
      setLoading(false)
    }
  }

  const scoreColor = result
    ? result.score >= 80 ? '#22c55e' : result.score >= 60 ? '#f59e0b' : '#ef4444'
    : ''

  return (
    <div className="tool-tab">
      {toast && <div className="chat-toast">{toast}</div>}
      <div className="tool-hint">Вставь текст на английском — найдём ошибки и исправим</div>
      <textarea
        className="tool-textarea"
        placeholder="Your English text here…"
        value={text}
        onChange={(e) => { setText(e.target.value); setResult(null) }}
        rows={5}
      />
      <button className="tool-submit-btn" onClick={handleCheck} disabled={loading || !text.trim()}>
        {loading ? t('tools.checking') : t('tools.check')}
      </button>

      {result && (
        <div className="tool-result">
          <div className="tool-score-row">
            <span className="tool-score" style={{ color: scoreColor }}>{result.score}/100</span>
            <span className="tool-level-badge">{result.level}</span>
          </div>
          <div className="tool-summary">{result.summary}</div>

          {result.errors.length === 0 ? (
            <div className="tool-no-errors">{t('tools.no_errors')}</div>
          ) : (
            <div className="tool-errors">
              {result.errors.map((e, i) => (
                <div key={i} className="tool-error-card">
                  <span className="tool-error-wrong">{e.original}</span>
                  <span className="tool-error-arrow">→</span>
                  <span className="tool-error-fix">{e.correction}</span>
                  <div className="tool-error-exp">{e.explanation}</div>
                </div>
              ))}
            </div>
          )}

          {result.errors.length > 0 && (
            <div className="tool-corrected-card">
              <div className="tool-corrected-label">Исправленный текст</div>
              <div className="tool-corrected-text">{result.corrected}</div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Improve tab ───────────────────────────────────────────────────────────────

function ImproveTab() {
  const [text, setText] = useState('')
  const [style, setStyle] = useState('native')
  const [result, setResult] = useState<ImproveResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const { t } = useLang()

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2500)
  }

  async function handleImprove() {
    if (!text.trim() || loading) return
    setLoading(true)
    setResult(null)
    try {
      const r = await improveText(text, style)
      setResult(r)
    } catch {
      showToast('Ошибка. Попробуй ещё раз.')
    } finally {
      setLoading(false)
    }
  }

  function handleCopy() {
    if (!result) return
    navigator.clipboard.writeText(result.improved).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  return (
    <div className="tool-tab">
      {toast && <div className="chat-toast">{toast}</div>}
      <div className="tool-hint">Вставь текст — получи улучшенную версию</div>

      <div className="tool-style-row">
        {STYLES.map((s) => (
          <button
            key={s.id}
            className={`tool-style-btn ${style === s.id ? 'active' : ''}`}
            onClick={() => { setStyle(s.id); setResult(null) }}
          >
            {s.label}
          </button>
        ))}
      </div>

      <textarea
        className="tool-textarea"
        placeholder="Your English text here…"
        value={text}
        onChange={(e) => { setText(e.target.value); setResult(null) }}
        rows={5}
      />
      <button className="tool-submit-btn" onClick={handleImprove} disabled={loading || !text.trim()}>
        {loading ? t('tools.improving') : t('tools.improve_btn')}
      </button>

      {result && (
        <div className="tool-result">
          <div className="tool-improved-card">
            <div className="tool-improved-header">
              <span className="tool-corrected-label">Улучшенный текст</span>
              <button className="tool-copy-btn" onClick={handleCopy}>
                {copied ? t('tools.copied') : t('tools.copy')}
              </button>
            </div>
            <div className="tool-corrected-text">{result.improved}</div>
          </div>

          {result.explanation && (
            <div className="tool-explanation">{result.explanation}</div>
          )}

          {result.changes.length > 0 && (
            <div className="tool-changes">
              <div className="tool-changes-title">Что изменилось</div>
              {result.changes.slice(0, 5).map((c, i) => (
                <div key={i} className="tool-change-row">
                  <span className="tool-error-wrong">{c.original}</span>
                  <span className="tool-error-arrow">→</span>
                  <span className="tool-error-fix">{c.improved}</span>
                  {c.reason && <div className="tool-error-exp">{c.reason}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Swipeable word card ───────────────────────────────────────────────────────

type SwipeState = 'idle' | 'added' | 'dismissed'

function SwipeWordCard({ w, onDone }: { w: ImageWord; onDone: (added: boolean) => void }) {
  const startX = useRef(0)
  const [dx, setDx] = useState(0)
  const [state, setState] = useState<SwipeState>('idle')

  const THRESHOLD = 72

  function onTouchStart(e: React.TouchEvent) {
    startX.current = e.touches[0].clientX
  }
  function onTouchMove(e: React.TouchEvent) {
    if (state !== 'idle') return
    setDx(e.touches[0].clientX - startX.current)
  }
  function onTouchEnd() {
    if (state !== 'idle') return
    if (dx > THRESHOLD) {
      setState('added')
      addWord(w.word).catch(() => {})
      setTimeout(() => onDone(true), 350)
    } else if (dx < -THRESHOLD) {
      setState('dismissed')
      setTimeout(() => onDone(false), 350)
    } else {
      setDx(0)
    }
  }

  const clampedDx = Math.max(-160, Math.min(160, dx))
  const ratio = Math.min(Math.abs(clampedDx) / THRESHOLD, 1)
  const isRight = clampedDx > 0

  let bg = 'var(--surface)'
  if (state === 'added')     bg = 'rgba(34,197,94,0.15)'
  else if (state === 'dismissed') bg = 'rgba(239,68,68,0.12)'
  else if (ratio > 0.1)     bg = isRight ? `rgba(34,197,94,${ratio * 0.18})` : `rgba(239,68,68,${ratio * 0.15})`

  const finalDx = state === 'added' ? 260 : state === 'dismissed' ? -260 : clampedDx

  return (
    <div
      className="tool-photo-word-card swipe-card"
      style={{
        transform: `translateX(${finalDx}px)`,
        background: bg,
        opacity: state !== 'idle' ? 0 : 1,
        transition: state !== 'idle' ? 'transform .35s ease, opacity .3s ease' : 'background .1s',
        position: 'relative',
        userSelect: 'none',
        touchAction: 'pan-y',
      }}
      onTouchStart={onTouchStart}
      onTouchMove={onTouchMove}
      onTouchEnd={onTouchEnd}
    >
      {/* hint icons */}
      {ratio > 0.15 && (
        <span className="swipe-hint" style={{ left: isRight ? 'auto' : 12, right: isRight ? 12 : 'auto', opacity: ratio }}>
          {isRight ? '✓' : '✕'}
        </span>
      )}
      <div className="tool-photo-word-top">
        <span className="tool-photo-word-en">{w.word}</span>
        {w.transcription && <span className="tool-photo-word-tr">[{w.transcription}]</span>}
        <span className="tool-photo-word-ru">{w.translation}</span>
      </div>
      {w.example && <div className="tool-photo-word-ex">{w.example}</div>}
    </div>
  )
}

// ── Photo translation tab ─────────────────────────────────────────────────────

function PhotoTab() {
  const [preview, setPreview] = useState<string | null>(null)
  const [result, setResult] = useState<ImageTranslateResult | null>(null)
  const [words, setWords] = useState<ImageWord[]>([])
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [noText, setNoText] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const { t } = useLang()

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2500)
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    if (file.type === 'image/svg+xml' || file.name.endsWith('.svg')) {
      showToast('SVG не поддерживается. Загрузи фото или скриншот.')
      return
    }
    setResult(null)
    setNoText(false)
    setPreview(URL.createObjectURL(file))
    handleTranslate(file)
  }

  async function handleTranslate(file: File) {
    setLoading(true)
    try {
      const r = await translateImage(file)
      if (!r.original && !r.translation) {
        setNoText(true)
      } else {
        setResult(r)
        setWords(r.words)
      }
    } catch {
      showToast('Не удалось обработать фото. Попробуй ещё раз.')
    } finally {
      setLoading(false)
    }
  }

  function handleReset() {
    setPreview(null)
    setResult(null)
    setWords([])
    setNoText(false)
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <div className="tool-tab">
      {toast && <div className="chat-toast">{toast}</div>}
      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
        style={{ display: 'none' }}
        onChange={handleFileChange}
      />

      {!preview ? (
        <>
          <div className="tool-hint">{t('tools.photo_hint')}</div>
          <button className="tool-photo-pick" onClick={() => inputRef.current?.click()}>
            <span className="tool-photo-icon">📸</span>
            <span>{t('tools.pick_photo')}</span>
          </button>
        </>
      ) : (
        <>
          <div className="tool-picture-wrap">
            <img src={preview} alt="uploaded" className="tool-picture loaded" />
          </div>

          {loading && <div className="tool-photo-loading">{t('tools.analyzing')}</div>}

          {noText && <div className="tool-no-errors">{t('tools.no_text')}</div>}

          {result && (
            <div className="tool-result">
              <div className="tool-photo-section">
                <div className="tool-photo-section-label">📝 Оригинал</div>
                <div className="tool-photo-section-body">{result.original}</div>
              </div>

              <div className="tool-photo-section">
                <div className="tool-photo-section-label">🇷🇺 Перевод</div>
                <div className="tool-photo-section-body">{result.translation}</div>
              </div>

              {words.length > 0 && (
                <div className="tool-photo-words">
                  <div className="tool-photo-words-header">
                    <span className="tool-photo-section-label" style={{ marginBottom: 0 }}>📚 Полезные слова</span>
                    <span className="swipe-meta">← убрать · в словарь →</span>
                  </div>
                  {words.map((w) => (
                    <SwipeWordCard
                      key={w.word}
                      w={w}
                      onDone={(added) => {
                        if (added) showToast(`«${w.word}» добавлено в словарь`)
                        setWords((prev) => prev.filter((x) => x.word !== w.word))
                      }}
                    />
                  ))}
                </div>
              )}
            </div>
          )}

          {!loading && (
            <button className="tool-next-btn" onClick={handleReset} style={{ marginTop: 4 }}>
              {t('tools.other_photo')}
            </button>
          )}
        </>
      )}
    </div>
  )
}

// ── Content tab ───────────────────────────────────────────────────────────────

function ContentTab() {
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<ContentResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [savedWords, setSavedWords] = useState<Set<string>>(new Set())
  const [quizIdx, setQuizIdx] = useState(0)
  const [quizAnswer, setQuizAnswer] = useState<string | null>(null)
  const [quizInput, setQuizInput] = useState('')
  const [quizDone, setQuizDone] = useState(false)
  const { t } = useLang()

  async function handleAnalyze() {
    if (!url.trim() || loading) return
    setLoading(true)
    setResult(null)
    setError(null)
    setQuizIdx(0)
    setQuizAnswer(null)
    setQuizInput('')
    setQuizDone(false)
    setSavedWords(new Set())
    try {
      const r = await analyzeContent(url.trim())
      setResult(r)
    } catch (e: any) {
      setError(e?.response?.data?.detail || t('tools.content.error'))
    } finally {
      setLoading(false)
    }
  }

  async function saveWord(w: ContentVocabItem) {
    try {
      await addWord(w.word)
      setSavedWords((prev) => new Set([...prev, w.word]))
    } catch {}
  }

  const exercises = result?.quiz?.exercises ?? []
  const ex = exercises[quizIdx]

  function checkAnswer(ans: string) {
    setQuizAnswer(ans)
  }

  function nextQ() {
    if (quizIdx + 1 >= exercises.length) {
      setQuizDone(true)
    } else {
      setQuizIdx(quizIdx + 1)
      setQuizAnswer(null)
      setQuizInput('')
    }
  }

  const isCorrect = (ans: string) => {
    if (!ex) return false
    if (ex.type === 'choice') return String(ex.correct) === ans
    return ans.trim().toLowerCase() === (ex.answer || '').trim().toLowerCase()
  }

  return (
    <div className="tool-tab">
      <div className="tool-hint">{t('tools.content.hint')}</div>
      <input
        className="tool-textarea"
        style={{ padding: '12px', fontSize: '14px' }}
        placeholder="https://youtube.com/watch?v=... или ссылка на статью"
        value={url}
        onChange={(e) => { setUrl(e.target.value); setResult(null); setError(null) }}
      />
      <button className="tool-submit-btn" onClick={handleAnalyze} disabled={loading || !url.trim()}>
        {loading ? <Dots /> : t('tools.content.analyze')}
      </button>
      {loading && <div className="tool-hint" style={{ textAlign: 'center' }}>{t('tools.content.loading')}</div>}
      {error && <div className="tool-summary" style={{ color: '#ef4444', border: '1px solid #ef4444', borderRadius: 10, padding: '10px 14px' }}>{error}</div>}

      {result && (
        <div className="tool-result">
          <div className="tool-summary" style={{ marginBottom: 0 }}>
            {result.source_type === 'youtube' ? '🎬 YouTube' : '📄 Статья'} · {result.vocab.length} {t('tools.content.vocab').replace('📚 ', '')}
          </div>

          {result.vocab.length > 0 && (
            <>
              <div className="tool-corrected-label" style={{ marginTop: 14 }}>{t('tools.content.vocab')}</div>
              {result.vocab.map((w, i) => (
                <div key={i} className="tool-error-card" style={{ flexDirection: 'column', gap: 4, alignItems: 'stretch' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <span style={{ fontWeight: 700, fontSize: 15 }}>{w.word}</span>
                      {w.transcription && <span style={{ color: 'var(--hint)', fontSize: 12, marginLeft: 6 }}>[{w.transcription}]</span>}
                      <span style={{ color: 'var(--hint)', fontSize: 13, marginLeft: 6 }}>— {w.translation}</span>
                    </div>
                    {!savedWords.has(w.word) ? (
                      <button className="fl-ready-btn" onClick={() => saveWord(w)} style={{ fontSize: 11, padding: '3px 10px', margin: 0 }}>+ Словарь</button>
                    ) : (
                      <span style={{ fontSize: 13, color: '#22c55e' }}>✓</span>
                    )}
                  </div>
                  {w.example && <div className="tool-error-exp">{w.example}</div>}
                </div>
              ))}
            </>
          )}

          {result.quiz && exercises.length > 0 && !quizDone && (
            <>
              <div className="tool-corrected-label" style={{ marginTop: 14 }}>{t('tools.content.quiz')} — {result.quiz.title}</div>
              <div className="tool-corrected-card">
                <div style={{ fontSize: 12, color: 'var(--hint)', marginBottom: 6 }}>{quizIdx + 1} / {exercises.length}</div>
                <div style={{ fontWeight: 600, marginBottom: 10 }}>{ex.prompt}</div>
                {ex.type === 'choice' && ex.options && (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {ex.options.map((opt, i) => {
                      const answered = quizAnswer !== null
                      const correct = String(i) === String(ex.correct)
                      const chosen = quizAnswer === String(i)
                      return (
                        <button
                          key={i}
                          onClick={() => !answered && checkAnswer(String(i))}
                          style={{
                            padding: '8px 12px', borderRadius: 10, border: '1.5px solid',
                            borderColor: answered ? (correct ? '#22c55e' : chosen ? '#ef4444' : 'var(--border)') : 'var(--border)',
                            background: answered ? (correct ? 'rgba(34,197,94,.1)' : chosen ? 'rgba(239,68,68,.1)' : 'var(--surface)') : 'var(--surface)',
                            textAlign: 'left', cursor: answered ? 'default' : 'pointer',
                            fontFamily: 'inherit', fontSize: 14, color: 'var(--text)',
                          }}
                        >{opt}</button>
                      )
                    })}
                  </div>
                )}
                {(ex.type === 'fill' || ex.type === 'translate') && (
                  <div style={{ display: 'flex', gap: 8 }}>
                    <input
                      className="tool-textarea"
                      style={{ padding: '8px 12px', fontSize: 14, flex: 1 }}
                      placeholder="Твой ответ…"
                      value={quizInput}
                      onChange={(e) => setQuizInput(e.target.value)}
                      disabled={quizAnswer !== null}
                    />
                    {quizAnswer === null && (
                      <button className="tool-submit-btn" style={{ flex: '0 0 auto', padding: '8px 14px' }}
                        onClick={() => checkAnswer(quizInput)}>✓</button>
                    )}
                  </div>
                )}
                {quizAnswer !== null && (
                  <div style={{ marginTop: 8, fontSize: 13 }}>
                    {isCorrect(quizAnswer)
                      ? <span style={{ color: '#22c55e' }}>✅ Верно!</span>
                      : <span style={{ color: '#ef4444' }}>❌ Ответ: <b>{ex.answer ?? ex.options?.[ex.correct ?? 0]}</b></span>}
                    {ex.hint && <span style={{ color: 'var(--hint)', marginLeft: 8 }}>{ex.hint}</span>}
                  </div>
                )}
                {quizAnswer !== null && (
                  <button className="tool-submit-btn" style={{ marginTop: 8 }} onClick={nextQ}>
                    {quizIdx + 1 < exercises.length ? 'Следующий →' : 'Завершить'}
                  </button>
                )}
              </div>
            </>
          )}
          {quizDone && (
            <div className="tool-no-errors">🎉 {t('tools.content.quiz_done')}</div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function ToolsPage() {
  const [tab, setTab] = useState<Tab>('grammar')
  const { t } = useLang()

  return (
    <div className="tools-page">
      <div className="tool-tabs">
        <button className={`tool-tab-btn ${tab === 'grammar' ? 'active' : ''}`} onClick={() => setTab('grammar')}>
          {t('tools.grammar')}
        </button>
        <button className={`tool-tab-btn ${tab === 'improve' ? 'active' : ''}`} onClick={() => setTab('improve')}>
          {t('tools.improve')}
        </button>
        <button className={`tool-tab-btn ${tab === 'picture' ? 'active' : ''}`} onClick={() => setTab('picture')}>
          {t('tools.photo')}
        </button>
        <button className={`tool-tab-btn ${tab === 'content' ? 'active' : ''}`} onClick={() => setTab('content')}>
          {t('tools.content.tab')}
        </button>
      </div>

      {tab === 'grammar' && <GrammarTab />}
      {tab === 'improve' && <ImproveTab />}
      {tab === 'picture' && <PhotoTab />}
      {tab === 'content' && <ContentTab />}
    </div>
  )
}
