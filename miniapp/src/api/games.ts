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

export async function finishMinefield(
  won: boolean, steps: number, minesHit: number, levels: number,
): Promise<{ xp: number }> {
  const { data } = await client.post('/games/minefield/finish', {
    won, steps, mines_hit: minesHit, levels,
  })
  return data
}
