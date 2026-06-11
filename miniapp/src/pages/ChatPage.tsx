import { useEffect, useRef, useState } from 'react'
import {
  awardXp,
  getContext,
  getInterviewTracks,
  getScenarios,
  resetContext,
  setScenario,
  startInterview,
  streamInterviewAnswer,
  streamMessage,
  transcribeAudio,
} from '../api/chat'
import type { ChatMessage, InterviewTrack, Scenario } from '../api/chat'

// ── Constants ──────────────────────────────────────────────────────────────────

const METRICS_RE = /\[\[METRICS:[^\]]*\]\]/g
const INTERVIEW_TAG_RE = /\[\[INTERVIEW[^\]]*\]\]/g

function stripTags(text: string): string {
  return text.replace(METRICS_RE, '').replace(INTERVIEW_TAG_RE, '').trimEnd()
}

// ── Bot message bubble with spoiler support ────────────────────────────────────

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

function BotBubble({ text, isReport }: { text: string; isReport?: boolean }) {
  const [revealed, setRevealed] = useState(false)
  const segments = parseSegments(text)
  const hasSpoiler = segments.some((s) => s.kind === 'spoiler')

  return (
    <div className={`chat-msg bot${isReport ? ' report' : ''}`}>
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

// ── Track picker sheet ─────────────────────────────────────────────────────────

function TrackSheet({
  tracks,
  onSelect,
  onClose,
}: {
  tracks: InterviewTrack[]
  onSelect: (id: string) => void
  onClose: () => void
}) {
  return (
    <div className="sheet-overlay" onClick={onClose}>
      <div className="sheet-panel" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-title">Выбери трек интервью</div>
        {tracks.map((t) => (
          <button key={t.id} className="scenario-row" onClick={() => onSelect(t.id)}>
            <span className="scenario-emoji">{t.emoji}</span>
            <div className="scenario-info">
              <div className="scenario-name">{t.name}</div>
              <div className="scenario-desc">{t.desc}</div>
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}

// ── Scenario picker sheet ──────────────────────────────────────────────────────

function ScenarioSheet({
  scenarios,
  current,
  onSelect,
  onInterview,
  onClose,
}: {
  scenarios: Scenario[]
  current: string | null
  onSelect: (id: string | null) => void
  onInterview: () => void
  onClose: () => void
}) {
  return (
    <div className="sheet-overlay" onClick={onClose}>
      <div className="sheet-panel" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-title">Выбери режим</div>
        <button className={`scenario-row ${!current ? 'active' : ''}`} onClick={() => onSelect(null)}>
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
        <button className="scenario-row" onClick={onInterview}>
          <span className="scenario-emoji">💼</span>
          <div className="scenario-info">
            <div className="scenario-name">Mock Interview</div>
            <div className="scenario-desc">5 вопросов, разбор каждого ответа, итоговый скор</div>
          </div>
        </button>
      </div>
    </div>
  )
}

// ── Main component ─────────────────────────────────────────────────────────────

type Mode = 'chat' | 'interview'

export default function ChatPage() {
  const [messages, setMessages] = useState<(ChatMessage & { isReport?: boolean })[]>([])
  const [scenarioId, setScenarioId] = useState<string | null>(null)
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [tracks, setTracks] = useState<InterviewTrack[]>([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [streamingText, setStreamingText] = useState('')
  const [showScenarios, setShowScenarios] = useState(false)
  const [showTracks, setShowTracks] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [mode, setMode] = useState<Mode>('chat')
  const [ivQnum, setIvQnum] = useState(1)
  const [ivTotal] = useState(5)
  const [recording, setRecording] = useState(false)
  const [transcribing, setTranscribing] = useState(false)

  const bottomRef = useRef<HTMLDivElement>(null)
  const cancelRef = useRef<(() => void) | null>(null)
  const mediaRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])

  useEffect(() => {
    Promise.all([getContext(), getScenarios(), getInterviewTracks()]).then(
      ([ctx, sc, tr]) => {
        setMessages(ctx.messages)
        setScenarioId(ctx.scenario_id)
        setScenarios(sc)
        setTracks(tr)
      }
    )
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamingText])

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2500)
  }

  // ── New chat / reset ──────────────────────────────────────────────────────────

  async function handleNewChat() {
    cancelRef.current?.()
    await resetContext()
    setMessages([])
    setStreamingText('')
    setStreaming(false)
    setScenarioId(null)
    setMode('chat')
    setIvQnum(1)
  }

  // ── Scenario select ───────────────────────────────────────────────────────────

  async function handleSelectScenario(id: string | null) {
    setShowScenarios(false)
    setScenarioId(id)
    setMode('chat')
    await setScenario(id)
    setMessages([])
    setStreamingText('')
  }

  // ── Interview start ───────────────────────────────────────────────────────────

  async function handleSelectTrack(trackId: string) {
    setShowTracks(false)
    setStreaming(true)
    setMode('interview')
    setMessages([])
    setStreamingText('')

    try {
      const { question, qnum } = await startInterview(trackId)
      setIvQnum(qnum)
      setMessages([{ role: 'assistant', text: question }])
    } catch {
      showToast('Не удалось начать интервью')
      setMode('chat')
    } finally {
      setStreaming(false)
    }
  }

  // ── Send message (chat mode) ──────────────────────────────────────────────────

  function handleSendChat(text: string) {
    setMessages((prev) => [...prev, { role: 'user', text }])
    setStreaming(true)
    setStreamingText('')
    let accum = ''

    cancelRef.current = streamMessage(text, scenarioId, (chunk) => {
      if (chunk.type === 'text') {
        accum += chunk.text
        setStreamingText(stripTags(accum))
      } else if (chunk.type === 'done') {
        setMessages((prev) => [...prev, { role: 'assistant', text: stripTags(accum) }])
        setStreamingText('')
        setStreaming(false)
        if (chunk.xp > 0) {
          awardXp(chunk.xp).catch(() => {})
          showToast(`+${chunk.xp} XP`)
        }
      } else {
        setStreaming(false)
        setStreamingText('')
        showToast('Ошибка соединения')
      }
    })
  }

  // ── Send answer (interview mode) ──────────────────────────────────────────────

  function handleSendInterview(text: string) {
    setMessages((prev) => [...prev, { role: 'user', text }])
    setStreaming(true)
    setStreamingText('')
    let accum = ''

    cancelRef.current = streamInterviewAnswer(text, (chunk) => {
      if (chunk.type === 'text') {
        accum += chunk.text
        setStreamingText(stripTags(accum))
      } else if (chunk.type === 'done') {
        setMessages((prev) => [...prev, { role: 'assistant', text: stripTags(accum) }])
        setStreamingText('')
        setStreaming(false)
        setIvQnum(chunk.qnum)
      } else if (chunk.type === 'final') {
        setMessages((prev) => [
          ...prev,
          { role: 'assistant', text: stripTags(accum) },
          { role: 'assistant', text: chunk.report, isReport: true },
        ])
        setStreamingText('')
        setStreaming(false)
        showToast('🏆 Интервью завершено!')
      } else {
        setStreaming(false)
        setStreamingText('')
        showToast('Ошибка соединения')
      }
    })
  }

  function handleSend() {
    const text = input.trim()
    if (!text || streaming) return
    setInput('')
    if (mode === 'interview') {
      handleSendInterview(text)
    } else {
      handleSendChat(text)
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  // ── Voice recording ───────────────────────────────────────────────────────────

  async function toggleRecording() {
    if (recording) {
      mediaRef.current?.stop()
      setRecording(false)
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mr = new MediaRecorder(stream)
      chunksRef.current = []

      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }

      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' })
        setTranscribing(true)
        try {
          const { text } = await transcribeAudio(blob)
          if (text) {
            if (mode === 'interview') handleSendInterview(text)
            else handleSendChat(text)
          }
        } catch {
          showToast('Не удалось распознать речь')
        } finally {
          setTranscribing(false)
        }
      }

      mr.start()
      mediaRef.current = mr
      setRecording(true)
    } catch {
      showToast('Нет доступа к микрофону')
    }
  }

  // ── Render ────────────────────────────────────────────────────────────────────

  const currentScenario = scenarios.find((s) => s.id === scenarioId)

  const headerTitle =
    mode === 'interview'
      ? `💼 Интервью — Q ${ivQnum}/${ivTotal}`
      : currentScenario
      ? `${currentScenario.emoji} ${currentScenario.name}`
      : '💬 Свободный чат'

  return (
    <div className="chat-page">
      {toast && <div className="chat-toast">{toast}</div>}

      {/* Header */}
      <div className="chat-header">
        <button
          className="chat-header-mode"
          onClick={() => !streaming && setShowScenarios(true)}
        >
          <span className="chat-mode-name">{headerTitle}</span>
          {mode === 'chat' && <span className="chat-mode-arrow">⌄</span>}
        </button>
        <button className="chat-newchat-btn" onClick={handleNewChat} title="Новый чат">
          ✎
        </button>
      </div>

      {/* Messages */}
      <div className="chat-messages">
        {messages.length === 0 && !streaming && (
          <div className="chat-empty">
            <div className="chat-empty-icon">{mode === 'interview' ? '💼' : '💬'}</div>
            <div className="chat-empty-title">
              {mode === 'interview' ? 'Mock Interview' : 'Начни разговор'}
            </div>
            <div className="chat-empty-hint">
              {mode === 'interview'
                ? 'Нажми ⌄ в шапке → Mock Interview → выбери трек'
                : 'Пиши по-английски — бот исправит ошибки и поможет говорить лучше'}
            </div>
          </div>
        )}

        {messages.map((msg, i) =>
          msg.role === 'user' ? (
            <div key={i} className="chat-msg user">{msg.text}</div>
          ) : (
            <BotBubble key={i} text={msg.text} isReport={msg.isReport} />
          )
        )}

        {streaming && (
          <BotBubble text={streamingText || '<span class="chat-cursor"></span>'} />
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="chat-input-row">
        <button
          className={`chat-mic-btn ${recording ? 'recording' : ''} ${transcribing ? 'loading' : ''}`}
          onClick={toggleRecording}
          disabled={streaming || transcribing}
          title={recording ? 'Остановить запись' : 'Голосовой ввод'}
        >
          {transcribing ? '…' : recording ? '⏹' : '🎤'}
        </button>
        <textarea
          className="chat-input"
          placeholder={recording ? 'Запись…' : 'Write in English…'}
          value={input}
          onChange={(e) => {
            setInput(e.target.value)
            e.target.style.height = 'auto'
            e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
          }}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={streaming || recording}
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
          onInterview={() => { setShowScenarios(false); setShowTracks(true) }}
          onClose={() => setShowScenarios(false)}
        />
      )}

      {/* Track sheet */}
      {showTracks && (
        <TrackSheet
          tracks={tracks}
          onSelect={handleSelectTrack}
          onClose={() => setShowTracks(false)}
        />
      )}
    </div>
  )
}
