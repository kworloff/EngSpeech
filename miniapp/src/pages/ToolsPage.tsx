import { useRef, useState } from 'react'
import { useLang } from '../i18n/LangContext'
import { checkGrammar, improveText, translateImage } from '../api/tools'
import type { GrammarResult, ImageTranslateResult, ImproveResult, ImageWord } from '../api/tools'
import { addWord } from '../api/vocab'

type Tab = 'grammar' | 'improve' | 'picture'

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
      </div>

      {tab === 'grammar' && <GrammarTab />}
      {tab === 'improve' && <ImproveTab />}
      {tab === 'picture' && <PhotoTab />}
    </div>
  )
}
