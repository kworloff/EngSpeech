import { useEffect, useState } from 'react'
import { checkGrammar, checkPicture, getPicture, improveText } from '../api/tools'
import type { GrammarResult, ImproveResult, PictureResult } from '../api/tools'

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
        {loading ? 'Проверяю…' : 'Проверить'}
      </button>

      {result && (
        <div className="tool-result">
          <div className="tool-score-row">
            <span className="tool-score" style={{ color: scoreColor }}>{result.score}/100</span>
            <span className="tool-level-badge">{result.level}</span>
          </div>
          <div className="tool-summary">{result.summary}</div>

          {result.errors.length === 0 ? (
            <div className="tool-no-errors">✅ Ошибок не найдено!</div>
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
        {loading ? 'Улучшаю…' : 'Улучшить'}
      </button>

      {result && (
        <div className="tool-result">
          <div className="tool-improved-card">
            <div className="tool-improved-header">
              <span className="tool-corrected-label">Улучшенный текст</span>
              <button className="tool-copy-btn" onClick={handleCopy}>
                {copied ? '✓ Скопировано' : 'Скопировать'}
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

// ── Picture tab ───────────────────────────────────────────────────────────────

function PictureTab() {
  const [imageUrl, setImageUrl] = useState<string | null>(null)
  const [imageLoaded, setImageLoaded] = useState(false)
  const [description, setDescription] = useState('')
  const [result, setResult] = useState<PictureResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2500)
  }

  useEffect(() => {
    getPicture().then(({ image_url }) => setImageUrl(image_url))
  }, [])

  function handleNewImage() {
    setImageUrl(null)
    setImageLoaded(false)
    setDescription('')
    setResult(null)
    getPicture().then(({ image_url }) => setImageUrl(image_url))
  }

  async function handleCheck() {
    if (!imageUrl || !description.trim() || loading) return
    setLoading(true)
    setResult(null)
    try {
      const r = await checkPicture(imageUrl, description)
      setResult(r)
    } catch {
      showToast('Ошибка. Попробуй ещё раз.')
    } finally {
      setLoading(false)
    }
  }

  const scoreColor = result
    ? result.score >= 70 ? '#22c55e' : result.score >= 50 ? '#f59e0b' : '#ef4444'
    : ''

  return (
    <div className="tool-tab">
      {toast && <div className="chat-toast">{toast}</div>}
      <div className="tool-hint">Опиши картинку по-английски как можно подробнее</div>

      <div className="tool-picture-wrap">
        {imageUrl ? (
          <img
            src={imageUrl}
            alt="Describe this"
            className={`tool-picture ${imageLoaded ? 'loaded' : ''}`}
            onLoad={() => setImageLoaded(true)}
          />
        ) : (
          <div className="tool-picture-placeholder">Загрузка…</div>
        )}
      </div>

      {imageLoaded && !result && (
        <>
          <textarea
            className="tool-textarea"
            placeholder="Describe what you see in the picture…"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={4}
          />
          <button className="tool-submit-btn" onClick={handleCheck} disabled={loading || !description.trim()}>
            {loading ? 'Проверяю…' : 'Проверить описание'}
          </button>
        </>
      )}

      {result && (
        <div className="tool-result">
          <div className="tool-score-row">
            <span className="tool-score" style={{ color: scoreColor }}>{result.score}/100</span>
            {result.xp > 0 && <span className="tool-xp-badge">+{result.xp} XP</span>}
          </div>
          <div className="tool-summary">{result.feedback}</div>
          {result.missed.length > 0 && (
            <div className="tool-missed">
              <div className="tool-changes-title">Что ты пропустил</div>
              {result.missed.map((m, i) => <div key={i} className="tool-missed-item">• {m}</div>)}
            </div>
          )}
          {result.vocab_tip && (
            <div className="tool-vocab-tip">💡 {result.vocab_tip}</div>
          )}
          <button className="tool-next-btn" onClick={handleNewImage}>Следующая картинка →</button>
        </div>
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function ToolsPage() {
  const [tab, setTab] = useState<Tab>('grammar')

  return (
    <div className="tools-page">
      <div className="tool-tabs">
        <button className={`tool-tab-btn ${tab === 'grammar' ? 'active' : ''}`} onClick={() => setTab('grammar')}>
          ✍️ Грамматика
        </button>
        <button className={`tool-tab-btn ${tab === 'improve' ? 'active' : ''}`} onClick={() => setTab('improve')}>
          ✨ Улучшить
        </button>
        <button className={`tool-tab-btn ${tab === 'picture' ? 'active' : ''}`} onClick={() => setTab('picture')}>
          🖼 Картинка
        </button>
      </div>

      {tab === 'grammar' && <GrammarTab />}
      {tab === 'improve' && <ImproveTab />}
      {tab === 'picture' && <PictureTab />}
    </div>
  )
}
