import { useEffect, useRef, useState } from 'react'
import Dots from '../components/Dots'
import {
  awardXp,
  getContext,
  getInterviewTracks,
  getScenarios,
  getShadowPhrase,
  getShadowTts,
  resetContext,
  scoreShadow,
  setScenario,
  startInterview,
  startIelts,
  streamInterviewAnswer,
  streamMessage,
  transcribeAudio,
} from '../api/chat'
import type { ChatMessage, InterviewTrack, Scenario, ShadowResult } from '../api/chat'
import { useLang } from '../i18n/LangContext'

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
  const { t } = useLang()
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
          {t('chat.show_tr')}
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
  const { t } = useLang()
  return (
    <div className="sheet-overlay" onClick={onClose}>
      <div className="sheet-panel" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-title">{t('chat.pick_track')}</div>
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
  onIelts,
  onShadowing,
  onClose,
}: {
  scenarios: Scenario[]
  current: string | null
  onSelect: (id: string | null) => void
  onInterview: () => void
  onIelts: () => void
  onShadowing: () => void
  onClose: () => void
}) {
  const { t } = useLang()
  return (
    <div className="sheet-overlay" onClick={onClose}>
      <div className="sheet-panel" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-title">{t('chat.pick_mode')}</div>
        <button className={`scenario-row ${!current ? 'active' : ''}`} onClick={() => onSelect(null)}>
          <span className="scenario-emoji">💬</span>
          <div className="scenario-info">
            <div className="scenario-name">{t('chat.free')}</div>
            <div className="scenario-desc">{t('chat.free_desc')}</div>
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
            <div className="scenario-desc">{t('chat.mock_desc')}</div>
          </div>
        </button>
        <button className="scenario-row" onClick={onIelts}>
          <span className="scenario-emoji">🎓</span>
          <div className="scenario-info">
            <div className="scenario-name">{t('chat.ielts')}</div>
            <div className="scenario-desc">{t('chat.ielts_desc')}</div>
          </div>
          {current === 'ielts' && <span className="scenario-check">✓</span>}
        </button>
        <button className="scenario-row" onClick={onShadowing}>
          <span className="scenario-emoji">🎙</span>
          <div className="scenario-info">
            <div className="scenario-name">Shadowing</div>
            <div className="scenario-desc">{t('chat.shadow_desc')}</div>
          </div>
        </button>
      </div>
    </div>
  )
}

// ── Main component ─────────────────────────────────────────────────────────────

type Mode = 'chat' | 'interview' | 'shadowing'

export default function ChatPage() {
  const { t } = useLang()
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
  const [shadowPhrase, setShadowPhrase] = useState<string | null>(null)
  const [shadowLoading, setShadowLoading] = useState(false)
  const [shadowPlaying, setShadowPlaying] = useState(false)
  const [shadowResult, setShadowResult] = useState<ShadowResult | null>(null)
  const [shadowAudioB64, setShadowAudioB64] = useState<string | null>(null)

  const bottomRef = useRef<HTMLDivElement>(null)
  const cancelRef = useRef<(() => void) | null>(null)
  const mediaRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const audioRef = useRef<HTMLAudioElement | null>(null)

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

  // ── Shadowing ─────────────────────────────────────────────────────────────────

  async function startIeltsSession() {
    setShowScenarios(false)
    setMessages([{ role: 'assistant', content: t('chat.ielts_starting') }])
    setScenarioId('ielts')
    try {
      const { text } = await startIelts()
      setMessages([{ role: 'assistant', content: text }])
    } catch {
      showToast(t('chat.ielts_err'))
      setScenarioId(null)
      setMessages([])
    }
  }

  async function startShadowing() {
    setShowScenarios(false)
    setMode('shadowing')
    setMessages([])
    setShadowResult(null)
    setShadowPhrase(null)
    setShadowAudioB64(null)
    setShadowLoading(true)
    try {
      const { phrase } = await getShadowPhrase()
      const { audio } = await getShadowTts(phrase)
      setShadowPhrase(phrase)
      setShadowAudioB64(audio)
    } catch {
      showToast(t('chat.phrase_err'))
      setMode('chat')
    } finally {
      setShadowLoading(false)
    }
  }

  async function loadNextShadowPhrase() {
    setShadowResult(null)
    setShadowPhrase(null)
    setShadowAudioB64(null)
    setShadowLoading(true)
    try {
      const { phrase } = await getShadowPhrase()
      const { audio } = await getShadowTts(phrase)
      setShadowPhrase(phrase)
      setShadowAudioB64(audio)
    } catch {
      showToast(t('chat.phrase_err'))
    } finally {
      setShadowLoading(false)
    }
  }

  function playPhrase() {
    if (!shadowAudioB64) return
    audioRef.current?.pause()
    const audio = new Audio(`data:audio/mpeg;base64,${shadowAudioB64}`)
    audioRef.current = audio
    setShadowPlaying(true)
    audio.onended = () => setShadowPlaying(false)
    audio.onerror = () => setShadowPlaying(false)
    audio.play().catch(() => setShadowPlaying(false))
  }

  // ── New chat / reset ──────────────────────────────────────────────────────────

  async function handleNewChat() {
    cancelRef.current?.()
    audioRef.current?.pause()
    await resetContext()
    setMessages([])
    setStreamingText('')
    setStreaming(false)
    setScenarioId(null)
    setMode('chat')
    setIvQnum(1)
    setShadowPhrase(null)
    setShadowResult(null)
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
      showToast(t('chat.interview_err'))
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
        showToast(t('chat.conn_err'))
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
        showToast(t('chat.interview_done'))
      } else {
        setStreaming(false)
        setStreamingText('')
        showToast(t('chat.conn_err'))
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
          if (mode === 'shadowing' && shadowPhrase) {
            const result = await scoreShadow(shadowPhrase, blob)
            setShadowResult(result)
            if (result.xp > 0) showToast(`+${result.xp} XP`)
          } else {
            const { text } = await transcribeAudio(blob)
            if (text) {
              if (mode === 'interview') handleSendInterview(text)
              else handleSendChat(text)
            }
          }
        } catch {
          showToast(t('chat.no_speech'))
        } finally {
          setTranscribing(false)
        }
      }

      mr.start()
      mediaRef.current = mr
      setRecording(true)
    } catch {
      showToast(t('chat.no_mic'))
    }
  }

  // ── Render ────────────────────────────────────────────────────────────────────

  const currentScenario = scenarios.find((s) => s.id === scenarioId)

  const headerTitle =
    mode === 'interview' ? `💼 ${t('chat.interview')} — Q ${ivQnum}/${ivTotal}`
    : mode === 'shadowing' ? '🎙 Shadowing'
    : currentScenario ? `${currentScenario.emoji} ${currentScenario.name}`
    : `💬 ${t('chat.free')}`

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
        <button className="chat-newchat-btn" onClick={handleNewChat} title={t('chat.new')}>
          ✎
        </button>
      </div>

      {/* Shadowing UI */}
      {mode === 'shadowing' && (
        <div className="shadow-area">
          {shadowLoading ? (
            <div className="shadow-loading">{t('chat.phrase_loading')}</div>
          ) : shadowPhrase ? (
            <>
              <div className="shadow-phrase-card">
                <div className="shadow-label">{t('chat.repeat')}</div>
                <div className="shadow-phrase">{shadowPhrase}</div>
                <button
                  className={`shadow-play-btn ${shadowPlaying ? 'playing' : ''}`}
                  onClick={playPhrase}
                  disabled={shadowPlaying || !shadowAudioB64}
                >
                  {shadowPlaying ? t('chat.playing') : t('chat.listen')}
                </button>
              </div>

              {shadowResult ? (
                <div className="shadow-result-card">
                  <div className={`shadow-score ${shadowResult.score >= 70 ? 'good' : shadowResult.score >= 50 ? 'ok' : 'bad'}`}>
                    {shadowResult.score}<span>/100</span>
                  </div>
                  <div className="shadow-attempt">«{shadowResult.attempt}»</div>
                  {shadowResult.wrong_words.length > 0 && (
                    <div className="shadow-errors">
                      {shadowResult.wrong_words.map((w, i) => (
                        <span key={i} className="shadow-error-chip">
                          {w.includes('→') ? w : `${w} — ${t('chat.missed')}`}
                        </span>
                      ))}
                    </div>
                  )}
                  <button className="shadow-next-btn" onClick={loadNextShadowPhrase}>
                    {t('chat.next_phrase')}
                  </button>
                </div>
              ) : (
                <div className="shadow-hint">
                  {t('chat.mic_hint')}
                </div>
              )}
            </>
          ) : null}
        </div>
      )}

      {/* Messages */}
      <div className="chat-messages" style={mode === 'shadowing' ? { display: 'none' } : {}}>
        {messages.length === 0 && !streaming && (
          <div className="chat-empty">
            <div className="chat-empty-icon">{mode === 'interview' ? '💼' : '💬'}</div>
            <div className="chat-empty-title">
              {mode === 'interview' ? 'Mock Interview' : t('chat.start_title')}
            </div>
            <div className="chat-empty-hint">
              {mode === 'interview' ? t('chat.interview_hint') : t('chat.start_hint')}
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
          {transcribing ? <Dots /> : recording ? '⏹' : '🎤'}
        </button>
        <textarea
          className="chat-input"
          placeholder={recording ? t('chat.recording') : 'Write in English…'}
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
          {streaming ? <Dots /> : '↑'}
        </button>
      </div>

      {/* Scenario sheet */}
      {showScenarios && (
        <ScenarioSheet
          scenarios={scenarios}
          current={scenarioId}
          onSelect={handleSelectScenario}
          onInterview={() => { setShowScenarios(false); setShowTracks(true) }}
          onIelts={startIeltsSession}
          onShadowing={startShadowing}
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
