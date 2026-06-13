import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLang } from '../i18n/LangContext'
import { startMinefield, finishMinefield } from '../api/games'
import type { MineCell, GameAchievement } from '../api/games'
import Dots from '../components/Dots'
import Patrol from '../games/Patrol'
import Flipper from '../games/Flipper'
import Frankenstein from '../games/Frankenstein'
import Contraband from '../games/Contraband'

// ── Minefield game ────────────────────────────────────────────────────────────

type CellState = 'hidden' | 'safe' | 'mine' | 'probed-safe' | 'probed-mine'

function moveTime(level: number): number {
  return Math.max(8 - (level - 1), 4) // 8с на 1-м уровне → 4с минимум
}

interface GameState {
  grid: MineCell[][]
  rows: number
  cols: number
  states: CellState[][]
  pos: [number, number] | null   // [row, col], null = ещё не вошёл на поле
  level: number
  lives: number
  probes: number
  probeMode: boolean
  steps: number
  minesHit: number
  over: 'lose' | null
  lastNote: string | null
  xp: number | null
  achievements: GameAchievement[]
  best: number
  levelUp: boolean               // флеш «Уровень N» при переходе
}

function Minefield({ onExit }: { onExit: () => void }) {
  const { t } = useLang()
  const [game, setGame] = useState<GameState | null>(null)
  const [loading, setLoading] = useState(false)
  const [timeLeft, setTimeLeft] = useState<number | null>(null)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const gameRef = useRef<GameState | null>(null)
  gameRef.current = game

  function stopTimer() {
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null }
    setTimeLeft(null)
  }

  function resetTimer(level: number) {
    if (timerRef.current) clearInterval(timerRef.current)
    setTimeLeft(moveTime(level))
    timerRef.current = setInterval(() => {
      setTimeLeft((t) => {
        if (t === null) return t
        if (t <= 1) {
          handleTimeout()
          return moveTime(gameRef.current?.level ?? 1)
        }
        return t - 1
      })
    }, 1000)
  }

  useEffect(() => () => stopTimer(), [])

  function handleTimeout() {
    const g = gameRef.current
    if (!g || g.over || !g.pos) return
    const lives = g.lives - 1
    if (lives <= 0) {
      endGame({ ...g, lives: 0, lastNote: '⏱ Время вышло!' })
    } else {
      setGame({ ...g, lives, lastNote: '⏱ Время вышло! −1 жизнь' })
    }
  }

  async function endGame(g: GameState) {
    stopTimer()
    const final = { ...g, over: 'lose' as const }
    setGame(final)
    const res = await finishMinefield(g.level > 1, g.steps, g.minesHit, g.level - 1)
      .catch(() => ({ xp: 0, achievements: [], best: 0 }))
    setGame((cur) => cur ? { ...cur, xp: res.xp, achievements: res.achievements, best: res.best } : cur)
  }

  async function newGame() {
    setLoading(true)
    stopTimer()
    try {
      const d = await startMinefield(1)
      setGame({
        grid: d.grid, rows: d.rows, cols: d.cols,
        states: Array.from({ length: d.rows }, () => Array(d.cols).fill('hidden') as CellState[]),
        pos: null, level: 1, lives: 3, probes: 3, probeMode: false,
        steps: 0, minesHit: 0, over: null, lastNote: null,
        xp: null, achievements: [], best: 0, levelUp: false,
      })
    } finally {
      setLoading(false)
    }
  }

  async function nextLevel(g: GameState) {
    stopTimer()
    setLoading(true)
    try {
      const lvl = g.level + 1
      const d = await startMinefield(lvl)
      setGame({
        ...g,
        grid: d.grid,
        states: Array.from({ length: d.rows }, () => Array(d.cols).fill('hidden') as CellState[]),
        pos: null, level: lvl,
        probes: Math.min(g.probes + 1, 3),
        probeMode: false, lastNote: null, levelUp: true,
      })
      setTimeout(() => setGame((cur) => cur ? { ...cur, levelUp: false } : cur), 1500)
    } finally {
      setLoading(false)
    }
  }

  function isAdjacent(g: GameState, r: number, c: number): boolean {
    if (!g.pos) return r === g.rows - 1
    const [pr, pc] = g.pos
    return Math.abs(pr - r) + Math.abs(pc - c) === 1
  }

  async function tapCell(r: number, c: number) {
    if (!game || game.over || loading) return
    const cell = game.grid[r][c]

    if (game.probeMode) {
      if (game.probes <= 0 || game.states[r][c] !== 'hidden') return
      const states = game.states.map((row) => [...row])
      states[r][c] = cell.safe ? 'probed-safe' : 'probed-mine'
      setGame({ ...game, states, probes: game.probes - 1, probeMode: false })
      return
    }

    if (!isAdjacent(game, r, c)) return
    if (game.states[r][c] === 'safe') {
      setGame({ ...game, pos: [r, c] })
      resetTimer(game.level)
      return
    }

    const states = game.states.map((row) => [...row])

    if (cell.safe) {
      states[r][c] = 'safe'
      const next: GameState = {
        ...game, states, pos: [r, c],
        steps: game.steps + 1, lastNote: null,
      }
      if (r === 0) {
        // раунд пройден → следующий уровень
        await nextLevel(next)
      } else {
        setGame(next)
        resetTimer(game.level)
      }
    } else {
      states[r][c] = 'mine'
      const lives = game.lives - 1
      const next: GameState = {
        ...game, states, lives,
        minesHit: game.minesHit + 1,
        lastNote: `${cell.word} — это «${cell.real}»${cell.note && cell.note !== `${cell.word} — это «${cell.real}»` ? `. ${cell.note}` : ''}`,
      }
      if (lives <= 0) {
        await endGame(next)
      } else {
        setGame(next)
        resetTimer(game.level)
      }
    }
  }

  if (!game) {
    return (
      <div className="mf-intro">
        <div className="mf-intro-icon">💣</div>
        <div className="mf-intro-title">{t('games.mf.title')}</div>
        <div className="mf-intro-text">
          {t('games.mf.intro')}
          <br /><br />
          {t('games.mf.rules')}
          <br /><br />
          {t('games.mf.xp_hint')}
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : t('games.mf.start')}
        </button>
        {loading && <div className="gp-gen-hint">{t('games.mf.ai_gen')}</div>}
        <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
      </div>
    )
  }

  const { grid, states, pos, over } = game
  const timeMax = moveTime(game.level)

  return (
    <div className="mf-game">
      {/* status bar */}
      <div className="mf-status">
        <span>{'❤️'.repeat(game.lives)}{'🖤'.repeat(Math.max(0, 3 - game.lives))}</span>
        <span className="mf-level-badge">{t('games.mf.level')} {game.level}</span>
        <button
          className={`mf-probe-btn ${game.probeMode ? 'active' : ''}`}
          onClick={() => setGame({ ...game, probeMode: !game.probeMode })}
          disabled={game.probes <= 0 || !!over}
        >
          🔍 ×{game.probes}
        </button>
      </div>

      {/* move timer */}
      {pos && !over && timeLeft !== null && (
        <div className="mf-timer">
          <div
            className={`mf-timer-fill ${timeLeft <= 2 ? 'danger' : ''}`}
            style={{ width: `${(timeLeft / timeMax) * 100}%` }}
          />
        </div>
      )}

      {game.levelUp && <div className="mf-levelup">{t('games.mf.levelup').replace('{n}', String(game.level))}</div>}

      <div className="mf-finish-label">{t('games.mf.finish')}</div>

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

      <div className="mf-start-label">
        {pos ? `${t('games.mf.steps')} ${game.steps}` : t('games.mf.start_hint')}
      </div>

      {game.lastNote && !over && (
        <div className="mf-note">💥 {game.lastNote}</div>
      )}

      {/* result */}
      {over && (
        <div className="mf-result lose">
          <div className="mf-result-title">
            {game.level > 1 ? t('games.mf.reached').replace('{n}', String(game.level)) : t('games.mf.died')}
          </div>
          <div className="mf-result-stats">
            {t('games.mf.level')} {game.level - 1} · {t('games.mf.steps')} {game.steps}
            {game.best > 0 && <> · {t('games.mf.record')} {game.best}</>}
          </div>

          {game.achievements.length > 0 && (
            <div className="mf-achievements">
              {game.achievements.map((a, i) => (
                <div key={i} className="mf-ach-row">
                  <span>{a.title}</span>
                  <span className="mf-ach-xp">+{a.xp} XP</span>
                </div>
              ))}
            </div>
          )}

          {game.lastNote && <div className="mf-note">{game.lastNote}</div>}
          <button className="tool-submit-btn" onClick={newGame}>{t('games.play_again')}</button>
          <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
        </div>
      )}
    </div>
  )
}

// ── Games hub ─────────────────────────────────────────────────────────────────

export default function GamesPage() {
  const [active, setActive] = useState<string | null>(null)
  const navigate = useNavigate()
  const { t } = useLang()

  if (active === 'minefield') {
    return (
      <div className="games-page">
        <Minefield onExit={() => setActive(null)} />
      </div>
    )
  }

  if (active === 'patrol') {
    return (
      <div className="games-page">
        <Patrol onExit={() => setActive(null)} />
      </div>
    )
  }

  if (active === 'flipper') {
    return (
      <div className="games-page">
        <Flipper onExit={() => setActive(null)} />
      </div>
    )
  }

  if (active === 'frankenstein') {
    return (
      <div className="games-page">
        <Frankenstein onExit={() => setActive(null)} />
      </div>
    )
  }

  if (active === 'contraband') {
    return (
      <div className="games-page">
        <Contraband onExit={() => setActive(null)} />
      </div>
    )
  }

  return (
    <div className="games-page">
      <div className="games-header">
        <button className="mf-back" onClick={() => navigate('/')}>←</button>
        <div className="daily-title">{t('games.title')}</div>
      </div>

      <button className="game-card" onClick={() => setActive('minefield')}>
        <span className="game-card-icon">💣</span>
        <div className="game-card-body">
          <div className="game-card-title">{t('games.mf.title')}</div>
          <div className="game-card-sub">{t('games.mf.desc')}</div>
        </div>
        <span className="task-arrow">›</span>
      </button>

      <button className="game-card" onClick={() => setActive('patrol')}>
        <span className="game-card-icon">👮</span>
        <div className="game-card-body">
          <div className="game-card-title">{t('games.gp.title')}</div>
          <div className="game-card-sub">{t('games.gp.desc')}</div>
        </div>
        <span className="task-arrow">›</span>
      </button>

      <button className="game-card" onClick={() => setActive('flipper')}>
        <span className="game-card-icon">🪞</span>
        <div className="game-card-body">
          <div className="game-card-title">{t('games.fl.title')}</div>
          <div className="game-card-sub">{t('games.fl.desc')}</div>
        </div>
        <span className="task-arrow">›</span>
      </button>

      <button className="game-card" onClick={() => setActive('frankenstein')}>
        <span className="game-card-icon">🧟</span>
        <div className="game-card-body">
          <div className="game-card-title">{t('games.fk.title')}</div>
          <div className="game-card-sub">{t('games.fk.desc')}</div>
        </div>
        <span className="task-arrow">›</span>
      </button>

      <button className="game-card" onClick={() => setActive('contraband')}>
        <span className="game-card-icon">🕵️</span>
        <div className="game-card-body">
          <div className="game-card-title">{t('games.cb.title')}</div>
          <div className="game-card-sub">{t('games.cb.desc')}</div>
        </div>
        <span className="task-arrow">›</span>
      </button>

      <div className="games-soon">
        <div className="games-soon-label">{t('games.coming_soon')}</div>
        <div className="games-soon-item">{t('games.soon.2')}</div>
        <div className="games-soon-item">{t('games.soon.3')}</div>
      </div>
    </div>
  )
}
