import client from './client'

export interface Progress {
  level: string
  xp: number
  streak: number
  checkin_streak: number
  subscription: string
  word_count: number
  due_count: number
  weak_topics: string[]
  xp_history: { date: string; xp: number }[]
}

export async function getProgress(): Promise<Progress> {
  const { data } = await client.get('/progress')
  return data
}
