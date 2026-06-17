import client from './client'
import { getInitData } from '../tg'

export interface Scenario {
  id: string
  emoji: string
  name: string
  desc: string
}

export interface InterviewTrack {
  id: string
  emoji: string
  name: string
  desc: string
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  text: string
}

export interface ContextResponse {
  messages: ChatMessage[]
  scenario_id: string | null
}

export async function getScenarios(): Promise<Scenario[]> {
  const { data } = await client.get('/chat/scenarios')
  return data
}

export async function getInterviewTracks(): Promise<InterviewTrack[]> {
  const { data } = await client.get('/chat/interview/tracks')
  return data
}

export async function getContext(): Promise<ContextResponse> {
  const { data } = await client.get('/chat/context')
  return data
}

export async function resetContext(): Promise<void> {
  await client.delete('/chat/context')
}

export async function setScenario(scenario_id: string | null): Promise<void> {
  await client.post('/chat/scenario', { scenario_id })
}

export async function awardXp(xp: number): Promise<void> {
  await client.post('/chat/xp', { xp })
}

export async function startInterview(track_id: string): Promise<{ question: string; qnum: number; total: number }> {
  const { data } = await client.post('/chat/interview/start', { track_id })
  return data
}

export async function startIelts(): Promise<{ text: string }> {
  const { data } = await client.post('/chat/ielts/start', {}, { timeout: 30_000 })
  return data
}

export async function transcribeAudio(blob: Blob): Promise<{ text: string }> {
  const ext = blob.type.includes('mp4') ? 'mp4'
    : blob.type.includes('ogg') ? 'ogg'
    : blob.type.includes('webm') ? 'webm'
    : 'audio'
  const form = new FormData()
  form.append('file', blob, `audio.${ext}`)
  const { data } = await client.post('/chat/transcribe', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

// ── SSE streaming helpers ──────────────────────────────────────────────────────

function _sseStream(
  url: string,
  body: object,
  onChunk: (obj: Record<string, unknown>) => void,
): () => void {
  const controller = new AbortController()
  const baseUrl = import.meta.env.VITE_API_URL || '/api'

  const run = async () => {
    const resp = await fetch(`${baseUrl}${url}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Telegram-Init-Data': getInitData(),
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    if (!resp.ok) {
      onChunk({ error: `HTTP ${resp.status}` })
      return
    }
    const reader = resp.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try { onChunk(JSON.parse(line.slice(6))) } catch {}
      }
    }
  }

  run().catch((e) => {
    if (e.name !== 'AbortError') onChunk({ error: String(e) })
  })

  return () => controller.abort()
}

export type StreamChunk =
  | { type: 'text'; text: string }
  | { type: 'done'; xp: number }
  | { type: 'error'; error: string }

export function streamMessage(
  text: string,
  scenarioId: string | null,
  onChunk: (chunk: StreamChunk) => void,
): () => void {
  return _sseStream('/chat/stream', { text, scenario_id: scenarioId }, (obj) => {
    if (obj.error) onChunk({ type: 'error', error: obj.error as string })
    else if (obj.done) onChunk({ type: 'done', xp: (obj.xp as number) ?? 0 })
    else if (obj.t !== undefined) onChunk({ type: 'text', text: obj.t as string })
  })
}

export interface ShadowResult {
  score: number
  wrong_words: string[]
  correct: number
  total: number
  xp: number
  attempt: string
}

export async function getShadowPhrase(): Promise<{ phrase: string }> {
  const { data } = await client.get('/chat/shadow/phrase')
  return data
}

export async function getShadowTts(phrase: string): Promise<{ audio: string }> {
  const { data } = await client.post('/chat/shadow/tts', { phrase })
  return data
}

export async function scoreShadow(phrase: string, blob: Blob): Promise<ShadowResult> {
  const ext = blob.type.includes('mp4') ? 'mp4' : blob.type.includes('ogg') ? 'ogg' : 'webm'
  const form = new FormData()
  form.append('phrase', phrase)
  form.append('file', blob, `audio.${ext}`)
  const { data } = await client.post('/chat/shadow/score', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export type InterviewChunk =
  | { type: 'text'; text: string }
  | { type: 'done'; qnum: number; total: number; isLast: false }
  | { type: 'final'; report: string; qnum: number; total: number }
  | { type: 'error'; error: string }

export function streamInterviewAnswer(
  answer: string,
  onChunk: (chunk: InterviewChunk) => void,
): () => void {
  return _sseStream('/chat/interview/stream', { answer }, (obj) => {
    if (obj.error) onChunk({ type: 'error', error: obj.error as string })
    else if (obj.done) {
      if (obj.is_last) {
        onChunk({ type: 'final', report: obj.report as string, qnum: obj.qnum as number, total: obj.total as number })
      } else {
        onChunk({ type: 'done', qnum: obj.qnum as number, total: obj.total as number, isLast: false })
      }
    } else if (obj.t !== undefined) {
      onChunk({ type: 'text', text: obj.t as string })
    }
  })
}
