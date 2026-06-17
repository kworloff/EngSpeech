import client from './client'

export interface Progress {
  first_name: string
  level: string
  xp: number
  xp_in_level: number
  xp_to_next: number
  next_level: string | null
  streak: number
  checkin_streak: number
  subscription: string
  word_count: number
  due_count: number
  weak_topics: string[]
  xp_history: { date: string; xp: number }[]
}

export interface Settings {
  first_name: string
  level: string
  subscription: string
  checkin_topic: string | null
  notifications_enabled: boolean
  created_at: string
  native_lang: string
}

export async function getProgress(): Promise<Progress> {
  const { data } = await client.get('/progress')
  return data
}

export async function getSettings(): Promise<Settings> {
  const { data } = await client.get('/progress/settings')
  return data
}

export async function getWeeklyPlan(): Promise<{ text: string; fresh: boolean }> {
  const { data } = await client.get('/progress/weekly-plan', { timeout: 30_000 })
  return data
}

export async function patchSettings(body: {
  checkin_topic?: string | null
  notifications_enabled?: boolean
  native_lang?: string
}): Promise<void> {
  await client.patch('/progress/settings', body)
}
