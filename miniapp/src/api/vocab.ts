import client from './client'

export interface Word {
  id: number
  word: string
  translation: string
  transcription: string | null
  example: string | null
  interval: number
  ease_factor: number
  next_review: string | null
}

export async function getDueWords(): Promise<Word[]> {
  const { data } = await client.get('/vocab/due')
  return data
}

export async function getAllWords(page = 1): Promise<{ words: Word[]; total: number }> {
  const { data } = await client.get('/vocab', { params: { page } })
  return data
}

export async function reviewWord(id: number, knew: boolean): Promise<void> {
  await client.post(`/vocab/${id}/review`, { knew })
}

export async function deleteWord(id: number): Promise<void> {
  await client.delete(`/vocab/${id}`)
}
