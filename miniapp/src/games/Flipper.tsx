import { useEffect, useRef, useState } from 'react'
import { startFlipper, finishFlipper } from '../api/games'
import type { FlipperRound, GameAchievement } from '../api/games'
import Dots from '../components/Dots'
import { useLang } from '../i18n/LangContext'

type Phase = 'memorize' | 'build' | 'correct' | 'wrong'

interface Session {
  rounds: FlipperRound[]
  idx: number
  phase: Phase
  selected: string[]
  available: boolean[]
  timeLeft: number
  mistakes: number
  lives: number
  solved: number
  perfect: number
  wrongTile: number | null
  over: boolean
  failReason: 'timeout' | 'lives' | 'done' | null
  xp: number | null
  achievements: GameAchievement[]
  best: number
}

export default function Flipper({ onExit }: { onExit: () => void }) {
  const { t } = useLang()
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
        mistakes: 0, lives: 3, solved: 0, perfect: 0, wrongTile: null,
        over: false, failReason: null, xp: null, achievements: [], best: 0,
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
    const lives = s.lives - 1
    if (lives <= 0) {
      endGame({ ...s, lives: 0, failReason: 'timeout' })
    } else {
      handleWrong({ ...s, lives, failReason: 'timeout' })
    }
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
      const newMistakes = s.mistakes + 1
      setSess({ ...s, wrongTile: tileIdx, mistakes: newMistakes })
      setTimeout(() => {
        setSess((cur) => {
          if (!cur) return cur
          const lives = cur.lives - 1
          if (lives <= 0) {
            endGame({ ...cur, lives: 0, wrongTile: null, failReason: 'lives' })
            return cur
          }
          return { ...cur, wrongTile: null, lives, phase: 'wrong' as Phase, perfect: 0 }
        })
      }, 500)
      return
    }

    const nextSess = { ...s, selected, available, wrongTile: null }

    if (selected.length === r.words.length) {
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
    setSess({ ...s, phase: 'wrong', perfect: 0 })
  }

  async function nextRound(s: Session) {
    const nextIdx = s.idx + 1
    if (nextIdx >= s.rounds.length) {
      await endGame({ ...s, failReason: 'done' })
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
        <div className="mf-intro-title">{t('games.fl.title')}</div>
        <div className="mf-intro-text" style={{ whiteSpace: 'pre-line' }}>
          {t('games.fl.intro')}
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : t('games.fl.start')}
        </button>
        {loading && <div className="gp-gen-hint">{t('games.fl.ai_gen')}</div>}
        <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
      </div>
    )
  }

  const r = sess.rounds[sess.idx]

  // ── End screen ──
  if (sess.over) {
    const title =
      sess.failReason === 'done' ? t('games.fl.end.done') :
      sess.failReason === 'lives' ? t('games.fl.end.lives') :
      t('games.fl.end.time')
    return (
      <div className="gp-result-wrap">
        <div className="mf-result lose">
          <div className="mf-result-title">{title}</div>
          <div className="mf-result-stats">
            {t('games.fl.stats').replace('{solved}', String(sess.solved)).replace('{total}', String(sess.rounds.length))}
            {sess.best > 0 && <> · {t('games.fl.record').replace('{n}', String(sess.best))}</>}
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
          {sess.xp === null && <div className="gp-gen-hint">{t('games.fl.saving')}</div>}
          <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
            {loading ? <Dots /> : t('games.fl.again')}
          </button>
          <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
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
    const verdict = won
      ? (sess.mistakes === 0 ? t('games.fl.verdict.perfect') : t('games.fl.verdict.ok'))
      : (sess.failReason === 'timeout' ? t('games.fl.verdict.timeout') : t('games.fl.verdict.miss'))
    return (
      <div className="fl-result-card">
        <div className="mf-status" style={{ width: '100%' }}>
          <span>{'❤️'.repeat(sess.lives)}{'🖤'.repeat(Math.max(0, 3 - sess.lives))}</span>
          <span className="fl-round-stats">
            {t('games.fl.phrase').replace('{n}', String(sess.idx + 1)).replace('{total}', String(sess.rounds.length))}
          </span>
        </div>
        <div className={`fl-verdict ${won ? 'ok' : 'miss'}`}>{verdict}</div>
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
        {r.translation && (
          <div className="fl-translation">
            <span className="fl-translation-label">{t('games.fl.translation')}</span>{' '}
            {r.translation}
          </div>
        )}
        <div className="fl-round-stats">{t('games.fl.solved').replace('{n}', String(newSolved))}</div>
        <div className="fl-btn-row">
          {sess.idx + 1 < sess.rounds.length ? (
            <button
              className="tool-submit-btn"
              onClick={() => nextRound({ ...sess, solved: newSolved })}
            >
              {t('games.fl.next')}
            </button>
          ) : (
            <button
              className="tool-submit-btn"
              onClick={() => endGame({ ...sess, solved: newSolved, failReason: 'done' })}
            >
              {t('games.fl.finish')}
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
          <span>{'❤️'.repeat(sess.lives)}{'🖤'.repeat(Math.max(0, 3 - sess.lives))}</span>
          <span className="mf-level-badge">
            {t('games.fl.phrase').replace('{n}', String(sess.idx + 1)).replace('{total}', String(sess.rounds.length))}
          </span>
          <span className="fl-timer-label">⏱ {sess.timeLeft}с</span>
        </div>
        <div className="fl-timer">
          <div className="fl-timer-fill" style={{ width: `${timePct}%` }} />
        </div>
        <div className="fl-memorize-hint">{t('games.fl.memorize')}</div>
        <div className="fl-phrase-box">
          {r.words.map((w, i) => <span key={i} className="fl-phrase-word">{w}</span>)}
        </div>
        <div className="fl-word-count">
          {t('games.fl.words').replace('{n}', String(r.words.length))}
          {r.traps.length > 0 && ` + ${r.traps.length} ${t('games.fl.traps_count').replace('+ {n} ', '')}`}
        </div>
        <button className="fl-ready-btn" onClick={beginBuild}>{t('games.fl.ready')}</button>
      </div>
    )
  }

  // ── Build phase ──
  return (
    <div className="fl-game">
      <div className="fl-top-bar">
        <span>{'❤️'.repeat(sess.lives)}{'🖤'.repeat(Math.max(0, 3 - sess.lives))}</span>
        <span className="mf-level-badge">
          {t('games.fl.phrase').replace('{n}', String(sess.idx + 1)).replace('{total}', String(sess.rounds.length))}
        </span>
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
          <span className="fl-answer-hint">{t('games.fl.tap_hint')}</span>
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
        <div className="fl-trap-hint">
          {t('games.fl.traps').replace('{n}', String(r.traps.length))}
        </div>
      )}
    </div>
  )
}
