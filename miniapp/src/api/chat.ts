import client from './client'
import { getInitData } from '../tg'

export interface Scenario {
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

export type StreamChunk =
  | { type: 'text'; text: string }
  | { type: 'done'; xp: number }
  | { type: 'error'; error: string }

export function streamMessage(
  text: string,
  scenarioId: string | null,
  onChunk: (chunk: StreamChunk) => void,
): () => void {
  const controller = new AbortController()

  const run = async () => {
    const baseUrl = import.meta.env.VITE_API_URL || '/api'
    const resp = await fetch(`${baseUrl}/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Telegram-Init-Data': getInitData(),
      },
      body: JSON.stringify({ text, scenario_id: scenarioId }),
      signal: controller.signal,
    })

    if (!resp.ok) {
      onChunk({ type: 'error', error: `HTTP ${resp.status}` })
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
        const payload = line.slice(6)
        try {
          const obj = JSON.parse(payload)
          if (obj.error) {
            onChunk({ type: 'error', error: obj.error })
          } else if (obj.done) {
            onChunk({ type: 'done', xp: obj.xp ?? 0 })
          } else if (obj.t !== undefined) {
            onChunk({ type: 'text', text: obj.t })
          }
        } catch {}
      }
    }
  }

  run().catch((e) => {
    if (e.name !== 'AbortError') {
      onChunk({ type: 'error', error: String(e) })
    }
  })

  return () => controller.abort()
}
