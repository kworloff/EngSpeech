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
