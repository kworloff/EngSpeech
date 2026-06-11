import client from './client'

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

export interface PictureResult {
  score: number
  feedback: string
  missed: string[]
  vocab_tip: string
  xp: number
}

export async function checkGrammar(text: string): Promise<GrammarResult> {
  const { data } = await client.post('/tools/grammar', { text })
  return data
}

export async function improveText(text: string, style: string): Promise<ImproveResult> {
  const { data } = await client.post('/tools/improve', { text, style })
  return data
}

export async function getPicture(): Promise<{ image_url: string; seed: number }> {
  const { data } = await client.get('/tools/picture')
  return data
}

export async function checkPicture(image_url: string, description: string): Promise<PictureResult> {
  const { data } = await client.post('/tools/picture/check', { image_url, description })
  return data
}
