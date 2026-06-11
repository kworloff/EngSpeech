import client from './client'

export interface DailyStatus {
  done: string[]
  checkin_done: boolean
  checkin_topic: string | null
  checkin_streak: number
  streak: number
  level: string
}

export interface WordOfDay {
  already_done: boolean
  xp: number
  level_up?: string | null
  word?: string
  transcription?: string
  translation?: string
  example?: string
  example_ru?: string
  tip?: string
}

export interface PhraseOfDay {
  already_done: boolean
  xp: number
  level_up?: string | null
  phrase?: string
  meaning?: string
  example?: string
  russian?: string
}

export interface QuizQuestion {
  q: string
  choices: string[]
}

export interface QuizResult {
  correct: boolean
  right_idx: number
  explanation: string
}

export interface QuizFinishRes {
  already_done: boolean
  correct: number
  total: number
  xp: number
  level_up?: string | null
  results: QuizResult[]
}

export interface CheckinStart {
  already_done: boolean
  topic?: string
  questions?: string[]
}

export interface CheckinSubmitRes {
  already_done: boolean
  xp: number
  streak: number
  level_up?: string | null
  feedbacks?: { question: string; answer: string; feedback: string }[]
}

export const getDailyStatus = (): Promise<DailyStatus> =>
  client.get('/daily').then((r) => r.data)

export const getWordOfDay = (): Promise<WordOfDay> =>
  client.post('/daily/word').then((r) => r.data)

export const getPhraseOfDay = (): Promise<PhraseOfDay> =>
  client.post('/daily/phrase').then((r) => r.data)

export const startQuiz = (): Promise<{ already_done: boolean; questions?: QuizQuestion[] }> =>
  client.post('/daily/quiz/start').then((r) => r.data)

export const finishQuiz = (answers: { question_idx: number; choice_idx: number }[]): Promise<QuizFinishRes> =>
  client.post('/daily/quiz/finish', answers).then((r) => r.data)

export const startCheckin = (): Promise<CheckinStart> =>
  client.post('/daily/checkin/start').then((r) => r.data)

export const submitCheckin = (answers: string[]): Promise<CheckinSubmitRes> =>
  client.post('/daily/checkin/submit', { answers }).then((r) => r.data)
