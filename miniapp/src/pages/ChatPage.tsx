import { useEffect, useRef, useState } from 'react'
import {
  awardXp,
  getContext,
  getScenarios,
  resetContext,
  setScenario,
  streamMessage,
} from '../api/chat'
import type { ChatMessage, Scenario } from '../api/chat'

function stripMetrics(text: string): string {
  // Remove [[METRICS:...]] anywhere in text (AI sometimes places it mid-stream)
  return text.replace(/\[\[METRICS:[^\]]*\]\]/g, '').trimEnd()
}

// ── Parse bot text into HTML and spoiler segments ─────────────────────────────

type Segment = { kind: 'html'; html: string } | { kind: 'spoiler'; html: string }

function parseSegments(text: string): Segment[] {
  const segments: Segment[] = []
  const parts = text.split(/(<tg-spoiler>[\s\S]*?<\/tg-spoiler>)/gi)
  for (let i = 0; i < parts.length; i++) {
    const part = parts[i]
    if (!part) continue
    const m = part.match(/^<tg-spoiler>([\s\S]*?)<\/tg-spoiler>$/i)
    if (m) {
      segments.push({ kind: 'spoiler', html: m[1] })
    } else {
      segments.push({ kind: 'html', html: part })
    }
  }
  return segments
}

function BotBubble({ text }: { text: string }) {
  const [revealed, setRevealed] = useState(false)
  const segments = parseSegments(text)
  const hasSpoiler = segments.some((s) => s.kind === 'spoiler')

  return (
    <div className="chat-msg bot">
      {segments.map((seg, i) =>
        seg.kind === 'html' ? (
          <span key={i} dangerouslySetInnerHTML={{ __html: seg.html }} />
        ) : revealed ? (
          <span key={i} className="chat-spoiler revealed" dangerouslySetInnerHTML={{ __html: seg.html }} />
        ) : null
      )}
      {hasSpoiler && !revealed && (
        <button className="spoiler-btn" onClick={() => setRevealed(true)}>
          🇷🇺 Показать перевод
        </button>
      )}
    </div>
  )
}

// ── Scenario picker sheet ─────────────────────────────────────────────────────

function ScenarioSheet({
  scenarios,
  current,
  onSelect,
  onClose,
}: {
  scenarios: Scenario[]
  current: string | null
  onSelect: (id: string | null) => void
  onClose: () => void
}) {
  return (
    <div className="sheet-overlay" onClick={onClose}>
      <div className="sheet-panel" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-title">Выбери режим</div>
        <button
          className={`scenario-row ${!current ? 'active' : ''}`}
          onClick={() => onSelect(null)}
        >
          <span className="scenario-emoji">💬</span>
          <div className="scenario-info">
            <div className="scenario-name">Свободный чат</div>
            <div className="scenario-desc">Говори на любые темы, бот исправляет и помогает</div>
          </div>
          {!current && <span className="scenario-check">✓</span>}
        </button>
        {scenarios.map((sc) => (
          <button
            key={sc.id}
            className={`scenario-row ${current === sc.id ? 'active' : ''}`}
            onClick={() => onSelect(sc.id)}
          >
            <span className="scenario-emoji">{sc.emoji}</span>
            <div className="scenario-info">
              <div className="scenario-name">{sc.name}</div>
              <div className="scenario-desc">{sc.desc}</div>
            </div>
            {current === sc.id && <span className="scenario-check">✓</span>}
          </button>
        ))}
      </div>
    </div>
  )
}

// ── Main component ─────────────────────────────────────────────────────────────

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [scenarioId, setScenarioId] = useState<string | null>(null)
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [streamingText, setStreamingText] = useState('')
  const [showScenarios, setShowScenarios] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const cancelRef = useRef<(() => void) | null>(null)

  useEffect(() => {
    Promise.all([getContext(), getScenarios()]).then(([ctx, sc]) => {
      setMessages(ctx.messages)
      setScenarioId(ctx.scenario_id)
      setScenarios(sc)
    })
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamingText])

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2000)
  }

  async function handleNewChat() {
    cancelRef.current?.()
    await resetContext()
    setMessages([])
    setStreamingText('')
    setStreaming(false)
    setScenarioId(null)
  }

  async function handleSelectScenario(id: string | null) {
    setShowScenarios(false)
    setScenarioId(id)
    await setScenario(id)
    setMessages([])
    setStreamingText('')
  }

  function handleSend() {
    const text = input.trim()
    if (!text || streaming) return
    setInput('')

    const userMsg: ChatMessage = { role: 'user', text }
    setMessages((prev) => [...prev, userMsg])
    setStreaming(true)
    setStreamingText('')

    let accum = ''

    cancelRef.current = streamMessage(text, scenarioId, (chunk) => {
      if (chunk.type === 'text') {
        accum += chunk.text
        setStreamingText(stripMetrics(accum))
      } else if (chunk.type === 'done') {
        const botMsg: ChatMessage = { role: 'assistant', text: stripMetrics(accum) }
        setMessages((prev) => [...prev, botMsg])
        setStreamingText('')
        setStreaming(false)
        if (chunk.xp > 0) {
          awardXp(chunk.xp).catch(() => {})
          showToast(`+${chunk.xp} XP`)
        }
      } else if (chunk.type === 'error') {
        setStreaming(false)
        setStreamingText('')
        showToast('Ошибка соединения. Попробуй ещё раз.')
      }
    })
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const currentScenario = scenarios.find((s) => s.id === scenarioId)

  return (
    <div className="chat-page">
      {toast && <div className="chat-toast">{toast}</div>}

      {/* Header */}
      <div className="chat-header">
        <button className="chat-header-mode" onClick={() => setShowScenarios(true)}>
          <span>{currentScenario ? currentScenario.emoji : '💬'}</span>
          <span className="chat-mode-name">
            {currentScenario ? currentScenario.name : 'Свободный чат'}
          </span>
          <span className="chat-mode-arrow">⌄</span>
        </button>
        <button className="chat-newchat-btn" onClick={handleNewChat} title="Новый чат">
          ✎
        </button>
      </div>

      {/* Messages */}
      <div className="chat-messages">
        {messages.length === 0 && !streaming && (
          <div className="chat-empty">
            <div className="chat-empty-icon">💬</div>
            <div className="chat-empty-title">Начни разговор</div>
            <div className="chat-empty-hint">
              Пиши по-английски — бот исправит ошибки и поможет говорить лучше
            </div>
          </div>
        )}

        {messages.map((msg, i) =>
          msg.role === 'user' ? (
            <div key={i} className="chat-msg user">{msg.text}</div>
          ) : (
            <BotBubble key={i} text={msg.text} />
          )
        )}

        {streaming && (
          <BotBubble text={streamingText || '<span class="chat-cursor"></span>'} />
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="chat-input-row">
        <textarea
          ref={inputRef}
          className="chat-input"
          placeholder="Write in English…"
          value={input}
          onChange={(e) => {
            setInput(e.target.value)
            e.target.style.height = 'auto'
            e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
          }}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={streaming}
        />
        <button
          className={`chat-send-btn ${streaming ? 'loading' : ''}`}
          onClick={handleSend}
          disabled={streaming || !input.trim()}
        >
          {streaming ? '…' : '↑'}
        </button>
      </div>

      {/* Scenario sheet */}
      {showScenarios && (
        <ScenarioSheet
          scenarios={scenarios}
          current={scenarioId}
          onSelect={handleSelectScenario}
          onClose={() => setShowScenarios(false)}
        />
      )}
    </div>
  )
}
