import client from './client'
import { getInitData } from '../tg'

export interface GrammarError {
  original: string
  correction: string
  explanation: string
}

export interface GrammarResult {
  score: number
  level: string
  errors: GrammarError[]
  corrected: string
  summary: string
}

export interface ImproveChange {
  original: string
  improved: string
  reason: string
}

export interface ImproveResult {
  improved: string
  changes: ImproveChange[]
  explanation: string
}

export interface ImageWord {
  word: string
  transcription: string
  translation: string
  example: string
}

export interface ImageTranslateResult {
  original: string
  translation: string
  words: ImageWord[]
}

export async function checkGrammar(text: string): Promise<GrammarResult> {
  const { data } = await client.post('/tools/grammar', { text })
  return data
}

export async function improveText(text: string, style: string): Promise<ImproveResult> {
  const { data } = await client.post('/tools/improve', { text, style })
  return data
}

export async function translateImage(file: File): Promise<ImageTranslateResult> {
  const form = new FormData()
  form.append('file', file)

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 100_000)

  const res = await fetch('/api/tools/translate-image', {
    method: 'POST',
    headers: { 'X-Telegram-Init-Data': getInitData() },
    body: form,
    signal: controller.signal,
  }).finally(() => clearTimeout(timer))

  if (!res.ok) throw new Error(`${res.status}`)
  return res.json()
}
