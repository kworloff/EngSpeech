import { useEffect, useRef, useState } from 'react'
import { startPatrol, finishPatrol } from '../api/games'
import type { PatrolMessage, GameAchievement } from '../api/games'
import Dots from '../components/Dots'

type MsgStatus = 'live' | 'caught' | 'missed' | 'false' | 'passed'

interface FeedMsg extends PatrolMessage {
  status: MsgStatus
}

const VISIBLE_WINDOW = 5   // сколько сообщений «живут» до истечения
const START_INTERVAL = 2400
const MIN_INTERVAL = 1200

interface GameState {
  pool: PatrolMessage[]
  feed: FeedMsg[]
  idx: number
  lives: number
  caught: number
  missed: number
  falseTaps: number
  over: boolean
  xp: number | null
  achievements: GameAchievement[]
  best: number
}

export default function Patrol({ onExit }: { onExit: () => void }) {
  const [game, setGame] = useState<GameState | null>(null)
  const [loading, setLoading] = useState(false)
  const feedRef = useRef<HTMLDivElement>(null)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const gameRef = useRef<GameState | null>(null)
  gameRef.current = game

  function stopLoop() {
    if (timerRef.current) { clearTimeout(timerRef.current); timerRef.current = null }
  }

  useEffect(() => () => stopLoop(), [])

  useEffect(() => {
    feedRef.current?.scrollTo({ top: feedRef.current.scrollHeight, behavior: 'smooth' })
  }, [game?.feed.length, game?.over])

  async function newGame() {
    setLoading(true)
    stopLoop()
    try {
      const d = await startPatrol()
      const g: GameState = {
        pool: d.messages, feed: [], idx: 0,
        lives: 3, caught: 0, missed: 0, falseTaps: 0,
        over: false, xp: null, achievements: [], best: 0,
      }
      setGame(g)
      scheduleTick(START_INTERVAL)
    } catch {
      setGame(null)
    } finally {
      setLoading(false)
    }
  }

  function intervalFor(idx: number): number {
    return Math.max(MIN_INTERVAL, START_INTERVAL - Math.floor(idx / 5) * 200)
  }

  function scheduleTick(delay: number) {
    stopLoop()
    timerRef.current = setTimeout(tick, delay)
  }

  function tick() {
    const g = gameRef.current
    if (!g || g.over) return

    let { lives, missed } = g
    const feed = [...g.feed]

    // истекает сообщение, вышедшее из окна
    const expireIdx = feed.length - VISIBLE_WINDOW
    if (expireIdx >= 0 && feed[expireIdx].status === 'live') {
      if (feed[expireIdx].error) {
        feed[expireIdx] = { ...feed[expireIdx], status: 'missed' }
        missed += 1
        lives -= 1
      } else {
        feed[expireIdx] = { ...feed[expireIdx], status: 'passed' }
      }
    }

    if (lives <= 0) {
      endGame({ ...g, feed, lives: 0, missed })
      return
    }

    // новое сообщение
    if (g.idx < g.pool.length) {
      feed.push({ ...g.pool[g.idx], status: 'live' })
      const next = { ...g, feed, idx: g.idx + 1, lives, missed }
      setGame(next)
      scheduleTick(intervalFor(next.idx))
    } else {
      // пул кончился — даём время дожить последним, потом конец
      const liveLeft = feed.some((m) => m.status === 'live')
      const next = { ...g, feed, lives, missed }
      setGame(next)
      if (liveLeft) {
        scheduleTick(intervalFor(g.idx))
      } else {
        endGame(next)
      }
    }
  }

  async function endGame(g: GameState) {
    stopLoop()
    // всё непойманное с ошибкой — помечаем как пропущенное для разбора
    const feed = g.feed.map((m) =>
      m.status === 'live' ? { ...m, status: (m.error ? 'missed' : 'passed') as MsgStatus } : m
    )
    setGame({ ...g, feed, over: true })
    const res = await finishPatrol(g.caught, g.missed, g.falseTaps)
      .catch(() => ({ xp: 0, achievements: [], best: 0 }))
    setGame((cur) => cur ? { ...cur, xp: res.xp, achievements: res.achievements, best: res.best } : cur)
  }

  function tapMessage(i: number) {
    const g = gameRef.current
    if (!g || g.over) return
    const msg = g.feed[i]
    if (msg.status !== 'live') return

    const feed = [...g.feed]
    if (msg.error) {
      feed[i] = { ...msg, status: 'caught' }
      setGame({ ...g, feed, caught: g.caught + 1 })
    } else {
      feed[i] = { ...msg, status: 'false' }
      const lives = g.lives - 1
      if (lives <= 0) {
        endGame({ ...g, feed, lives: 0, falseTaps: g.falseTaps + 1 })
      } else {
        setGame({ ...g, feed, lives, falseTaps: g.falseTaps + 1 })
      }
    }
  }

  // ── Intro ──
  if (!game) {
    return (
      <div className="mf-intro">
        <div className="mf-intro-icon">👮</div>
        <div className="mf-intro-title">Граммар-патруль</div>
        <div className="mf-intro-text">
          В групповом чате мелькают сообщения. <b>Тапни по сообщению с ошибкой</b> — арестуй нарушителя,
          пока оно не уехало вверх.
          <br /><br />
          Тап по чистому сообщению = ложное обвинение −1 ❤️.
          Пропустил ошибку = −1 ❤️. Осторожно: есть приманки!
          <br /><br />
          ❤️ 3 жизни · скорость растёт · XP за рекорды арестов
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : 'Заступить на дежурство'}
        </button>
        {loading && <div className="gp-gen-hint">AI генерирует чат под твой уровень…</div>}
        <button className="mf-back" onClick={onExit}>← Игры</button>
      </div>
    )
  }

  // ── Result ──
  if (game.over) {
    const errors = game.feed.filter((m) => m.error)
    return (
      <div className="gp-result-wrap">
        <div className="mf-result lose">
          <div className="mf-result-title">
            {game.lives > 0 ? '🏁 Смена окончена!' : '🚨 Отстранён от службы'}
          </div>
          <div className="mf-result-stats">
            Арестов: {game.caught} · Пропущено: {game.missed} · Ложных: {game.falseTaps}
            {game.best > 0 && <> · Рекорд: {game.best}</>}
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

          <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
            {loading ? <Dots /> : 'Ещё смену'}
          </button>
          <button className="mf-back" onClick={onExit}>← Игры</button>
        </div>

        {errors.length > 0 && (
          <div className="gp-review">
            <div className="tool-photo-section-label">📋 Разбор нарушений</div>
            {errors.map((m) => (
              <div key={m.id} className={`gp-review-card ${m.status === 'caught' ? 'ok' : 'miss'}`}>
                <div className="gp-review-status">{m.status === 'caught' ? '✓ Пойман' : '✕ Ушёл'}</div>
                <div className="gp-review-wrong">{m.text}</div>
                <div className="gp-review-fix">→ {m.fix}</div>
                {m.note && <div className="gp-review-note">{m.note}</div>}
              </div>
            ))}
          </div>
        )}
      </div>
    )
  }

  // ── Game ──
  return (
    <div className="gp-game">
      <div className="mf-status">
        <span>{'❤️'.repeat(game.lives)}{'🖤'.repeat(Math.max(0, 3 - game.lives))}</span>
        <span className="gp-score">🚔 {game.caught}</span>
        <span className="mf-steps">{game.idx}/{game.pool.length}</span>
      </div>

      <div className="gp-feed" ref={feedRef}>
        {game.feed.map((m, i) => (
          <button
            key={m.id}
            className={`gp-msg ${m.status}`}
            onClick={() => tapMessage(i)}
          >
            <span className="gp-msg-name">{m.name}</span>
            <span className="gp-msg-text">{m.text}</span>
            {m.status === 'caught' && <span className="gp-msg-badge">🚔</span>}
            {m.status === 'missed' && <span className="gp-msg-badge">💨</span>}
            {m.status === 'false' && (
              <span className="gp-msg-false-note">
                Ложное обвинение! {m.note || 'Здесь всё правильно.'}
              </span>
            )}
          </button>
        ))}
      </div>
    </div>
  )
}
