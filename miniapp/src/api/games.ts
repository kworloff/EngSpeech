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
