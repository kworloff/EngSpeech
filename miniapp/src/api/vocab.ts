import client from './client'

export interface Word {
  id: number
  word: string
  translation: string
  transcription: string | null
  examples: string[]
  interval: number
  ease_factor: number
  next_review: string | null
}

export async function getDueWords(): Promise<Word[]> {
  const { data } = await client.get('/vocab/due')
  return data
}

export async function getAllWords(page = 1, q = ''): Promise<{ words: Word[]; total: number }> {
  const { data } = await client.get('/vocab', { params: { page, q } })
  return data
}

export interface VocabStats {
  total: number
  learned: number
  learning: number
  new: number
}

export async function getVocabStats(): Promise<VocabStats> {
  const { data } = await client.get('/vocab/stats')
  return data
}

export async function addWord(word: string): Promise<Word> {
  const { data } = await client.post('/vocab', { word })
  return data
}

export async function reviewWord(id: number, knew: boolean): Promise<void> {
  await client.post(`/vocab/${id}/review`, { knew })
}

export async function deleteWord(id: number): Promise<void> {
  await client.delete(`/vocab/${id}`)
}
