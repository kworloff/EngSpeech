import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { startMinefield, finishMinefield } from '../api/games'
import type { MineCell } from '../api/games'
import Dots from '../components/Dots'

// ── Minefield game ────────────────────────────────────────────────────────────

type CellState = 'hidden' | 'safe' | 'mine' | 'probed-safe' | 'probed-mine'

interface GameState {
  grid: MineCell[][]
  rows: number
  cols: number
  states: CellState[][]
  pos: [number, number] | null   // [row, col], null = ещё не вошёл на поле
  lives: number
  probes: number
  probeMode: boolean
  steps: number
  minesHit: number
  over: 'win' | 'lose' | null
  lastNote: string | null
  xp: number | null
}

function Minefield({ onExit }: { onExit: () => void }) {
  const [game, setGame] = useState<GameState | null>(null)
  const [loading, setLoading] = useState(false)

  async function newGame() {
    setLoading(true)
    try {
      const d = await startMinefield()
      setGame({
        grid: d.grid,
        rows: d.rows,
        cols: d.cols,
        states: Array.from({ length: d.rows }, () => Array(d.cols).fill('hidden') as CellState[]),
        pos: null,
        lives: 3,
        probes: 3,
        probeMode: false,
        steps: 0,
        minesHit: 0,
        over: null,
        lastNote: null,
        xp: null,
      })
    } finally {
      setLoading(false)
    }
  }

  function isAdjacent(g: GameState, r: number, c: number): boolean {
    if (!g.pos) return r === g.rows - 1 // вход — любая клетка нижнего ряда
    const [pr, pc] = g.pos
    return Math.abs(pr - r) + Math.abs(pc - c) === 1
  }

  async function tapCell(r: number, c: number) {
    if (!game || game.over) return
    const cell = game.grid[r][c]

    // Режим щупа: вскрыть без шага
    if (game.probeMode) {
      if (game.probes <= 0 || game.states[r][c] !== 'hidden') return
      const states = game.states.map((row) => [...row])
      states[r][c] = cell.safe ? 'probed-safe' : 'probed-mine'
      setGame({ ...game, states, probes: game.probes - 1, probeMode: false })
      return
    }

    if (!isAdjacent(game, r, c)) return
    if (game.states[r][c] === 'safe') {
      // повторный заход на пройденную клетку — просто перемещение
      setGame({ ...game, pos: [r, c] })
      return
    }

    const states = game.states.map((row) => [...row])

    if (cell.safe) {
      states[r][c] = 'safe'
      const won = r === 0
      const next: GameState = {
        ...game, states, pos: [r, c],
        steps: game.steps + 1, lastNote: null,
        over: won ? 'win' : null,
      }
      setGame(next)
      if (won) {
        const res = await finishMinefield(true, next.steps, next.minesHit).catch(() => ({ xp: 0 }))
        setGame((g) => g ? { ...g, xp: res.xp } : g)
      }
    } else {
      states[r][c] = 'mine'
      const lives = game.lives - 1
      const lost = lives <= 0
      const next: GameState = {
        ...game, states, lives,
        minesHit: game.minesHit + 1,
        lastNote: `${cell.word} — это «${cell.real}». ${cell.note}`,
        over: lost ? 'lose' : null,
      }
      setGame(next)
      if (lost) {
        const res = await finishMinefield(false, next.steps, next.minesHit).catch(() => ({ xp: 0 }))
        setGame((g) => g ? { ...g, xp: res.xp } : g)
      }
    }
  }

  if (!game) {
    return (
      <div className="mf-intro">
        <div className="mf-intro-icon">💣</div>
        <div className="mf-intro-title">Минное поле</div>
        <div className="mf-intro-text">
          Пройди с нижнего ряда до верхнего. На каждой клетке — слово и перевод.
          Перевод верный — клетка безопасна. <b>Ложный друг переводчика — взрыв!</b>
          <br /><br />
          ❤️ 3 жизни · 🔍 3 щупа (вскрыть клетку без шага)
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : 'Начать'}
        </button>
        <button className="mf-back" onClick={onExit}>← Игры</button>
      </div>
    )
  }

  const { grid, states, pos, over } = game

  return (
    <div className="mf-game">
      {/* status bar */}
      <div className="mf-status">
        <span>{'❤️'.repeat(game.lives)}{'🖤'.repeat(3 - game.lives)}</span>
        <button
          className={`mf-probe-btn ${game.probeMode ? 'active' : ''}`}
          onClick={() => setGame({ ...game, probeMode: !game.probeMode })}
          disabled={game.probes <= 0 || !!over}
        >
          🔍 Щуп ×{game.probes}
        </button>
        <span className="mf-steps">Шагов: {game.steps}</span>
      </div>

      <div className="mf-finish-label">🏁 Финиш</div>

      {/* grid */}
      <div className="mf-grid" style={{ gridTemplateColumns: `repeat(${game.cols}, 1fr)` }}>
        {grid.map((row, r) =>
          row.map((cell, c) => {
            const st = states[r][c]
            const here = pos && pos[0] === r && pos[1] === c
            const reachable = !over && st !== 'mine' && isAdjacent(game, r, c)
            return (
              <button
                key={`${r}-${c}`}
                className={[
                  'mf-cell',
                  st,
                  here ? 'here' : '',
                  reachable && !game.probeMode ? 'reachable' : '',
                  game.probeMode && st === 'hidden' ? 'probe-target' : '',
                ].join(' ')}
                onClick={() => tapCell(r, c)}
              >
                <span className="mf-word">{cell.word}</span>
                <span className="mf-shown">{cell.shown}</span>
                {st === 'mine' && <span className="mf-boom">💥</span>}
                {st === 'probed-mine' && <span className="mf-flag">⚠️</span>}
                {st === 'probed-safe' && <span className="mf-flag">✓</span>}
                {here && <span className="mf-player">🚶</span>}
              </button>
            )
          })
        )}
      </div>

      <div className="mf-start-label">Старт — выбери клетку нижнего ряда</div>

      {/* note after explosion */}
      {game.lastNote && !over && (
        <div className="mf-note">💥 {game.lastNote}</div>
      )}

      {/* result */}
      {over && (
        <div className={`mf-result ${over}`}>
          <div className="mf-result-title">
            {over === 'win' ? '🏆 Поле пройдено!' : '💀 Подорвался…'}
          </div>
          <div className="mf-result-stats">
            Шагов: {game.steps} · Взрывов: {game.minesHit}
            {game.xp != null && <> · <b>+{game.xp} XP</b></>}
          </div>
          {game.lastNote && over === 'lose' && <div className="mf-note">{game.lastNote}</div>}
          <button className="tool-submit-btn" onClick={newGame}>Играть ещё</button>
          <button className="mf-back" onClick={onExit}>← Игры</button>
        </div>
      )}
    </div>
  )
}

// ── Games hub ─────────────────────────────────────────────────────────────────

export default function GamesPage() {
  const [active, setActive] = useState<string | null>(null)
  const navigate = useNavigate()

  if (active === 'minefield') {
    return (
      <div className="games-page">
        <Minefield onExit={() => setActive(null)} />
      </div>
    )
  }

  return (
    <div className="games-page">
      <div className="games-header">
        <button className="mf-back" onClick={() => navigate('/')}>←</button>
        <div className="daily-title">Игры</div>
      </div>

      <button className="game-card" onClick={() => setActive('minefield')}>
        <span className="game-card-icon">💣</span>
        <div className="game-card-body">
          <div className="game-card-title">Минное поле</div>
          <div className="game-card-sub">Пройди поле, не наступив на ложного друга переводчика</div>
        </div>
        <span className="task-arrow">›</span>
      </button>

      <div className="games-soon">
        <div className="games-soon-label">Скоро</div>
        <div className="games-soon-item">🕵️ Контрабанда — поймай слово-самозванца</div>
        <div className="games-soon-item">🧩 Эмодзи-шифр — угадай идиому по ребусу</div>
        <div className="games-soon-item">💬 Час пик — small talk на выживание</div>
      </div>
    </div>
  )
}
