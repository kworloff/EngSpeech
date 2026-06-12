import { useEffect, useRef, useState } from 'react'
import { startFlipper, finishFlipper } from '../api/games'
import type { FlipperRound, GameAchievement } from '../api/games'
import Dots from '../components/Dots'

type Phase = 'memorize' | 'build' | 'correct' | 'wrong'

interface Session {
  rounds: FlipperRound[]
  idx: number
  phase: Phase
  selected: string[]        // слова в порядке нажатия
  available: boolean[]      // какие тайлы ещё доступны (по индексу в tiles)
  timeLeft: number
  mistakes: number          // в текущей фразе
  solved: number
  perfect: number           // без ошибок в фразе
  wrongTile: number | null  // индекс тайла, подсвеченного красным
  over: boolean
  xp: number | null
  achievements: GameAchievement[]
  best: number
}

export default function Flipper({ onExit }: { onExit: () => void }) {
  const [sess, setSess] = useState<Session | null>(null)
  const [loading, setLoading] = useState(false)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const sessRef = useRef<Session | null>(null)
  sessRef.current = sess

  useEffect(() => () => clearTimer(), [])

  function clearTimer() {
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null }
  }

  function startTimer(seconds: number, onTick: (t: number) => void, onEnd: () => void) {
    clearTimer()
    onTick(seconds)
    timerRef.current = setInterval(() => {
      const s = sessRef.current
      if (!s) return
      const newT = s.timeLeft - 1
      if (newT <= 0) {
        clearTimer()
        onEnd()
      } else {
        setSess((cur) => cur ? { ...cur, timeLeft: newT } : cur)
      }
    }, 1000)
  }

  async function newGame() {
    setLoading(true)
    clearTimer()
    try {
      const d = await startFlipper()
      const r = d.rounds[0]
      startMemorize({
        rounds: d.rounds, idx: 0, phase: 'memorize',
        selected: [], available: r.tiles.map(() => true),
        timeLeft: r.mem_time,
        mistakes: 0, solved: 0, perfect: 0, wrongTile: null,
        over: false, xp: null, achievements: [], best: 0,
      })
    } catch {
      setLoading(false)
    }
  }

  function startMemorize(s: Session) {
    setLoading(false)
    const r = s.rounds[s.idx]
    const next = { ...s, phase: 'memorize' as Phase, timeLeft: r.mem_time }
    setSess(next)
    startTimer(r.mem_time,
      (t) => setSess((cur) => cur ? { ...cur, timeLeft: t } : cur),
      () => beginBuild(),
    )
  }

  function beginBuild() {
    clearTimer()
    const s = sessRef.current
    if (!s) return
    const r = s.rounds[s.idx]
    const next = {
      ...s, phase: 'build' as Phase,
      selected: [], available: r.tiles.map(() => true),
      timeLeft: r.build_time, mistakes: 0, wrongTile: null,
    }
    setSess(next)
    startTimer(r.build_time,
      (t) => setSess((cur) => cur ? { ...cur, timeLeft: t } : cur),
      () => handleTimeout(),
    )
  }

  function handleTimeout() {
    const s = sessRef.current
    if (!s || s.phase !== 'build') return
    handleWrong(s)
  }

  function tapTile(tileIdx: number) {
    const s = sessRef.current
    if (!s || s.phase !== 'build') return
    if (!s.available[tileIdx]) return

    const r = s.rounds[s.idx]
    const available = [...s.available]
    available[tileIdx] = false
    const selected = [...s.selected, r.tiles[tileIdx]]
    const pos = selected.length - 1
    const expected = r.words[pos]

    if (r.tiles[tileIdx] !== expected) {
      // неверный тайл — флаш красного, вернуть
      setSess({ ...s, wrongTile: tileIdx, mistakes: s.mistakes + 1 })
      setTimeout(() => {
        setSess((cur) => cur ? { ...cur, wrongTile: null } : cur)
      }, 500)
      return
    }

    const nextSess = { ...s, selected, available, wrongTile: null }

    if (selected.length === r.words.length) {
      // фраза собрана верно
      clearTimer()
      const perfect = nextSess.mistakes === 0 ? s.perfect + 1 : 0
      setSess({ ...nextSess, phase: 'correct', perfect })
    } else {
      setSess(nextSess)
    }
  }

  function removeLast() {
    const s = sessRef.current
    if (!s || s.phase !== 'build' || s.selected.length === 0) return
    const r = s.rounds[s.idx]
    const selected = s.selected.slice(0, -1)
    const lastWord = s.selected[s.selected.length - 1]
    const available = [...s.available]
    // возвращаем последний тайл
    for (let i = r.tiles.length - 1; i >= 0; i--) {
      if (!available[i] && r.tiles[i] === lastWord) {
        available[i] = true
        break
      }
    }
    setSess({ ...s, selected, available })
  }

  function handleWrong(s: Session) {
    clearTimer()
    setSess({ ...s, phase: 'wrong' })
  }

  async function nextRound(s: Session) {
    const nextIdx = s.idx + 1
    if (nextIdx >= s.rounds.length) {
      await endGame(s)
      return
    }
    const r = s.rounds[nextIdx]
    startMemorize({
      ...s, idx: nextIdx,
      available: r.tiles.map(() => true),
      selected: [], mistakes: 0, wrongTile: null,
    })
  }

  async function endGame(s: Session) {
    clearTimer()
    setSess({ ...s, over: true })
    const res = await finishFlipper(s.solved, s.perfect, s.rounds[s.idx]?.words.length ?? 0)
      .catch(() => ({ xp: 0, achievements: [], best: 0 }))
    setSess((cur) => cur ? { ...cur, xp: res.xp, achievements: res.achievements, best: res.best } : cur)
  }

  // ── Intro ──
  if (!sess) {
    return (
      <div className="mf-intro">
        <div className="mf-intro-icon">🪞</div>
        <div className="mf-intro-title">Перевёртыш</div>
        <div className="mf-intro-text">
          Фраза мелькает — запомни! Потом собери её из перемешанных слов.
          <br /><br />
          Чем дальше — тем длиннее фраза, короче время запоминания
          и больше слов-ловушек которых не было в оригинале.
          <br /><br />
          XP за рекорды и серии без ошибок 🔥
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : 'Начать'}
        </button>
        {loading && <div className="gp-gen-hint">AI подбирает фразы под твой уровень…</div>}
        <button className="mf-back" onClick={onExit}>← Игры</button>
      </div>
    )
  }

  const r = sess.rounds[sess.idx]

  // ── End screen ──
  if (sess.over) {
    return (
      <div className="gp-result-wrap">
        <div className="mf-result lose">
          <div className="mf-result-title">🪞 Сессия окончена</div>
          <div className="mf-result-stats">
            Собрал: {sess.solved} фраз · Серия без ошибок: {sess.perfect}
            {sess.best > 0 && <> · Рекорд: {sess.best}</>}
          </div>
          {sess.achievements.length > 0 && (
            <div className="mf-achievements">
              {sess.achievements.map((a, i) => (
                <div key={i} className="mf-ach-row">
                  <span>{a.title}</span>
                  <span className="mf-ach-xp">+{a.xp} XP</span>
                </div>
              ))}
            </div>
          )}
          {sess.xp === null && <div className="gp-gen-hint">Сохраняю результат…</div>}
          <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
            {loading ? <Dots /> : 'Ещё раз'}
          </button>
          <button className="mf-back" onClick={onExit}>← Игры</button>
        </div>
      </div>
    )
  }

  const timeMax = sess.phase === 'memorize' ? r.mem_time : r.build_time
  const timePct = (sess.timeLeft / timeMax) * 100

  // ── Result cards ──
  if (sess.phase === 'correct' || sess.phase === 'wrong') {
    const won = sess.phase === 'correct'
    const newSolved = won ? sess.solved + 1 : sess.solved
    return (
      <div className="fl-result-card">
        <div className={`fl-verdict ${won ? 'ok' : 'miss'}`}>
          {won ? (sess.mistakes === 0 ? '🔥 Без ошибок!' : '✅ Собрал!') : '⏱ Не успел'}
        </div>
        <div className="fl-phrase-reveal">
          {r.words.map((w, i) => (
            <span
              key={i}
              className={`fl-word-chip ${won ? 'ok' : (sess.selected[i] === w ? 'ok' : 'miss')}`}
            >
              {w}
            </span>
          ))}
        </div>
        <div className="fl-round-stats">
          Фраза {sess.idx + 1} / {sess.rounds.length} · Собрано: {newSolved}
        </div>
        <div className="fl-btn-row">
          {sess.idx + 1 < sess.rounds.length ? (
            <button
              className="tool-submit-btn"
              onClick={() => nextRound({ ...sess, solved: newSolved })}
            >
              Следующая →
            </button>
          ) : (
            <button
              className="tool-submit-btn"
              onClick={() => endGame({ ...sess, solved: newSolved })}
            >
              Завершить
            </button>
          )}
        </div>
      </div>
    )
  }

  // ── Memorize phase ──
  if (sess.phase === 'memorize') {
    return (
      <div className="fl-game">
        <div className="fl-top-bar">
          <span className="mf-level-badge">Фраза {sess.idx + 1}/{sess.rounds.length}</span>
          <span className="fl-timer-label">⏱ {sess.timeLeft}с</span>
        </div>
        <div className="fl-timer">
          <div className="fl-timer-fill" style={{ width: `${timePct}%` }} />
        </div>
        <div className="fl-memorize-hint">Запомни фразу</div>
        <div className="fl-phrase-box">
          {r.words.map((w, i) => <span key={i} className="fl-phrase-word">{w}</span>)}
        </div>
        <div className="fl-word-count">{r.words.length} слов{r.traps.length > 0 ? ` + ${r.traps.length} ловушк${r.traps.length === 1 ? 'а' : 'и'}` : ''}</div>
        <button className="fl-ready-btn" onClick={beginBuild}>Готов →</button>
      </div>
    )
  }

  // ── Build phase ──
  return (
    <div className="fl-game">
      <div className="fl-top-bar">
        <span className="mf-level-badge">Фраза {sess.idx + 1}/{sess.rounds.length}</span>
        <span className={`fl-timer-label ${sess.timeLeft <= 4 ? 'danger' : ''}`}>⏱ {sess.timeLeft}с</span>
      </div>
      <div className="fl-timer">
        <div
          className={`fl-timer-fill ${sess.timeLeft <= 4 ? 'danger' : ''}`}
          style={{ width: `${timePct}%`, transition: 'width 1s linear' }}
        />
      </div>

      {/* Answer bar */}
      <div className="fl-answer-bar">
        {sess.selected.length === 0 ? (
          <span className="fl-answer-hint">Тапай слова по порядку…</span>
        ) : (
          sess.selected.map((w, i) => (
            <span key={i} className="fl-answer-word">{w}</span>
          ))
        )}
        {sess.selected.length > 0 && (
          <button className="fl-undo-btn" onClick={removeLast}>⌫</button>
        )}
      </div>

      {/* Tiles */}
      <div className="fl-tiles">
        {r.tiles.map((word, i) => {
          const avail = sess.available[i]
          const isWrong = sess.wrongTile === i
          return (
            <button
              key={i}
              className={`fl-tile ${!avail ? 'used' : ''} ${isWrong ? 'wrong' : ''}`}
              onClick={() => tapTile(i)}
              disabled={!avail}
            >
              {word}
            </button>
          )
        })}
      </div>

      {r.traps.length > 0 && (
        <div className="fl-trap-hint">⚠️ Среди тайлов {r.traps.length} лишних слова</div>
      )}
    </div>
  )
}
