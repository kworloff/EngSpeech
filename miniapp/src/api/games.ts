import client from './client'

export interface MineCell {
  word: string
  shown: string
  safe: boolean
  real: string
  note: string
}

export interface MinefieldStart {
  rows: number
  cols: number
  grid: MineCell[][]
  level: number
  ai: boolean
}

export async function startMinefield(level = 1): Promise<MinefieldStart> {
  const { data } = await client.post('/games/minefield/start', { level })
  return data
}

export interface GameAchievement {
  title: string
  xp: number
}

export interface MinefieldFinish {
  xp: number
  achievements: GameAchievement[]
  best: number
}

export async function finishMinefield(
  won: boolean, steps: number, minesHit: number, levels: number,
): Promise<MinefieldFinish> {
  const { data } = await client.post('/games/minefield/finish', {
    won, steps, mines_hit: minesHit, levels,
  })
  return data
}

// ── Grammar Patrol ────────────────────────────────────────────────────────────

export interface PatrolMessage {
  id: number
  name: string
  text: string
  error: boolean
  fix: string
  note: string
}

export interface PatrolFinish {
  xp: number
  achievements: GameAchievement[]
  best: number
}

export async function startPatrol(): Promise<{ messages: PatrolMessage[] }> {
  const { data } = await client.post('/games/patrol/start', {}, { timeout: 40_000 })
  return data
}

// ── Flipper ───────────────────────────────────────────────────────────────────

export interface FlipperRound {
  phrase: string
  translation: string
  words: string[]
  tiles: string[]
  traps: string[]
  mem_time: number
  build_time: number
}

export interface FlipperFinish {
  xp: number
  achievements: GameAchievement[]
  best: number
}

export async function startFlipper(): Promise<{ rounds: FlipperRound[]; ai: boolean }> {
  const { data } = await client.post('/games/flipper/start', {}, { timeout: 40_000 })
  return data
}

export async function finishFlipper(
  solved: number, perfect: number, longest: number,
): Promise<FlipperFinish> {
  const { data } = await client.post('/games/flipper/finish', { solved, perfect, longest })
  return data
}

export async function finishPatrol(
  caught: number, missed: number, falseTaps: number,
): Promise<PatrolFinish> {
  const { data } = await client.post('/games/patrol/finish', {
    caught, missed, false_taps: falseTaps,
  })
  return data
}

// ── Frankenstein ──────────────────────────────────────────────────────────────

export interface FrankensteinRound {
  word: string
  morphemes: string[]
  definition: string
  tiles: string[]
  family: Array<{ word: string; gloss: string }>
  hint: string
  build_time: number
}

export interface FrankensteinFinish {
  xp: number
  achievements: GameAchievement[]
  best: number
}

export async function startFrankenstein(): Promise<{ rounds: FrankensteinRound[]; ai: boolean }> {
  const { data } = await client.post('/games/frankenstein/start', {}, { timeout: 40_000 })
  return data
}

export async function finishFrankenstein(solved: number, longest: number): Promise<FrankensteinFinish> {
  const { data } = await client.post('/games/frankenstein/finish', { solved, longest })
  return data
}

// ── Contraband ────────────────────────────────────────────────────────────────

export interface ContrabandWord {
  word: string
  valid: boolean   // true = real English word, false = fake
  note: string     // explanation in native_lang
}

export interface ContrabandFinish {
  xp: number
  achievements: GameAchievement[]
  best: number
}

export async function startContraband(): Promise<{ words: ContrabandWord[]; ai: boolean }> {
  const { data } = await client.post('/games/contraband/start', {}, { timeout: 40_000 })
  return data
}

export async function finishContraband(caught: number, missed: number, falseTaps: number): Promise<ContrabandFinish> {
  const { data } = await client.post('/games/contraband/finish', { caught, missed, false_taps: falseTaps })
  return data
}
