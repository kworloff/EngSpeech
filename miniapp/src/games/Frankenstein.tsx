import { useEffect, useRef, useState } from 'react'
import { startFrankenstein, finishFrankenstein } from '../api/games'
import type { FrankensteinRound, GameAchievement } from '../api/games'
import Dots from '../components/Dots'
import { useLang } from '../i18n/LangContext'

type Phase = 'building' | 'result' | 'over'

interface Session {
  rounds: FrankensteinRound[]
  idx: number
  phase: Phase
  assembled: string[]       // morphemes placed so far (in order)
  usedTileIdx: number[]     // indices of tiles consumed
  available: boolean[]      // tile slot availability
  timeLeft: number
  lives: number
  solved: number
  wasCorrect: boolean
  failReason: 'timeout' | 'done' | null
  wrongFlash: boolean
  longestWord: string
  xp: number | null
  achievements: GameAchievement[]
  best: number
}

export default function Frankenstein({ onExit }: { onExit: () => void }) {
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

  function startTimer(seconds: number) {
    clearTimer()
    setSess((cur) => cur ? { ...cur, timeLeft: seconds } : cur)
    timerRef.current = setInterval(() => {
      setSess((cur) => {
        if (!cur || cur.phase !== 'building') return cur
        const newT = cur.timeLeft - 1
        if (newT <= 0) {
          clearTimer()
          handleTimeout(cur)
          return cur
        }
        return { ...cur, timeLeft: newT }
      })
    }, 1000)
  }

  function handleTimeout(s: Session) {
    const lives = s.lives - 1
    setSess({
      ...s,
      phase: 'result',
      wasCorrect: false,
      lives,
      failReason: lives <= 0 ? null : s.failReason,
    })
  }

  async function newGame() {
    setLoading(true)
    clearTimer()
    try {
      const d = await startFrankenstein()
      const r = d.rounds[0]
      const s: Session = {
        rounds: d.rounds, idx: 0, phase: 'building',
        assembled: [], usedTileIdx: [], available: r.tiles.map(() => true),
        timeLeft: r.build_time, lives: 3, solved: 0,
        wasCorrect: false, failReason: null, wrongFlash: false,
        longestWord: '', xp: null, achievements: [], best: 0,
      }
      setSess(s)
      startTimer(r.build_time)
    } catch {
      setLoading(false)
    } finally {
      setLoading(false)
    }
  }

  function tapTile(tileIdx: number) {
    const s = sessRef.current
    if (!s || s.phase !== 'building' || !s.available[tileIdx]) return

    const r = s.rounds[s.idx]
    const newAssembled = [...s.assembled, r.tiles[tileIdx]]
    const newUsed = [...s.usedTileIdx, tileIdx]
    const newAvail = [...s.available]
    newAvail[tileIdx] = false

    if (newAssembled.length < r.morphemes.length) {
      setSess({ ...s, assembled: newAssembled, usedTileIdx: newUsed, available: newAvail })
      return
    }

    // all slots filled — check
    clearTimer()
    const correct = newAssembled.join('') === r.word
    if (correct) {
      const longest = r.word.length > s.longestWord.length ? r.word : s.longestWord
      setSess({ ...s, assembled: newAssembled, usedTileIdx: newUsed, available: newAvail, phase: 'result', wasCorrect: true, solved: s.solved + 1, longestWord: longest })
    } else {
      const newLives = s.lives - 1
      setSess({ ...s, assembled: newAssembled, usedTileIdx: newUsed, available: newAvail, phase: 'result', wasCorrect: false, lives: newLives })
    }
  }

  function undoLast() {
    const s = sessRef.current
    if (!s || s.phase !== 'building' || s.assembled.length === 0) return
    const lastTileIdx = s.usedTileIdx[s.usedTileIdx.length - 1]
    const newAvail = [...s.available]
    newAvail[lastTileIdx] = true
    setSess({
      ...s,
      assembled: s.assembled.slice(0, -1),
      usedTileIdx: s.usedTileIdx.slice(0, -1),
      available: newAvail,
    })
  }

  function nextRound(s: Session) {
    if (s.lives <= 0) {
      endGame({ ...s, failReason: 'done' })
      return
    }
    const nextIdx = s.idx + 1
    if (nextIdx >= s.rounds.length) {
      endGame({ ...s, failReason: 'done' })
      return
    }
    const r = s.rounds[nextIdx]
    const next: Session = {
      ...s, idx: nextIdx, phase: 'building',
      assembled: [], usedTileIdx: [], available: r.tiles.map(() => true),
      timeLeft: r.build_time, wasCorrect: false, wrongFlash: false,
    }
    setSess(next)
    startTimer(r.build_time)
  }

  async function endGame(s: Session) {
    clearTimer()
    setSess({ ...s, phase: 'over', over: true } as any)
    const res = await finishFrankenstein(s.solved, s.longestWord.length)
      .catch(() => ({ xp: 0, achievements: [], best: 0 }))
    setSess((cur) => cur ? { ...cur, xp: res.xp, achievements: res.achievements, best: res.best } : cur)
  }

  // ── Intro ──
  if (!sess) {
    return (
      <div className="mf-intro">
        <div className="mf-intro-icon">🧟</div>
        <div className="mf-intro-title">{t('games.fk.title')}</div>
        <div className="mf-intro-text" style={{ whiteSpace: 'pre-line' }}>
          {t('games.fk.intro')}
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : t('games.fk.start')}
        </button>
        {loading && <div className="gp-gen-hint">{t('games.fk.ai_gen')}</div>}
        <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
      </div>
    )
  }

  // ── Game over ──
  if ((sess as any).over) {
    const title = sess.failReason === 'done' ? t('games.fk.end.done') : t('games.fk.end.lives')
    return (
      <div className="gp-result-wrap">
        <div className="mf-result lose">
          <div className="mf-result-title">{title}</div>
          <div className="mf-result-stats">
            {t('games.fk.stats').replace('{solved}', String(sess.solved)).replace('{total}', String(sess.rounds.length))}
            {sess.longestWord && <> · {t('games.fk.longest').replace('{word}', sess.longestWord)}</>}
            {sess.best > 0 && <> · {t('games.fk.record').replace('{n}', String(sess.best))}</>}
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
          {sess.xp === null && <div className="gp-gen-hint">{t('games.fk.saving')}</div>}
          <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
            {loading ? <Dots /> : t('games.fk.again')}
          </button>
          <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
        </div>
      </div>
    )
  }

  const r = sess.rounds[sess.idx]
  const timeMax = r.build_time
  const timePct = Math.max(0, (sess.timeLeft / timeMax) * 100)

  // ── Result phase ──
  if (sess.phase === 'result') {
    return (
      <div className="fk-result-card">
        <div className="mf-status" style={{ width: '100%' }}>
          <span>{'❤️'.repeat(sess.lives)}{'🖤'.repeat(Math.max(0, 3 - sess.lives))}</span>
          <span className="fl-round-stats">
            {t('games.fk.word_n').replace('{n}', String(sess.idx + 1)).replace('{total}', String(sess.rounds.length))}
          </span>
        </div>

        <div className={`fl-verdict ${sess.wasCorrect ? 'ok' : 'miss'}`}>
          {sess.wasCorrect ? t('games.fk.verdict.ok') : t('games.fk.verdict.wrong')}
        </div>

        <div className="fk-word-reveal">{r.word}</div>

        {r.hint && (
          <div className="fk-hint-block">
            <span className="fk-hint-label">{t('games.fk.hint_label')}</span> {r.hint}
          </div>
        )}

        {r.family.length > 0 && (
          <div className="fk-family-block">
            <div className="fk-family-label">{t('games.fk.family_label')}</div>
            <div className="fk-family-list">
              {r.family.map((f, i) => (
                <div key={i} className="fk-family-item">
                  <span className="fk-family-word">{f.word}</span>
                  <span className="fk-family-gloss">{f.gloss}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="fl-round-stats">{t('games.fk.solved').replace('{n}', String(sess.solved))}</div>

        <div className="fl-btn-row">
          {sess.idx + 1 < sess.rounds.length && sess.lives > 0 ? (
            <button className="tool-submit-btn" onClick={() => nextRound(sess)}>
              {t('games.fk.next')}
            </button>
          ) : (
            <button className="tool-submit-btn" onClick={() => endGame({ ...sess, failReason: 'done' })}>
              {t('games.fk.finish')}
            </button>
          )}
        </div>
      </div>
    )
  }

  // ── Building phase ──
  return (
    <div className="fk-game">
      {/* Status bar */}
      <div className="fl-top-bar">
        <span>{'❤️'.repeat(sess.lives)}{'🖤'.repeat(Math.max(0, 3 - sess.lives))}</span>
        <span className="mf-level-badge">
          {t('games.fk.word_n').replace('{n}', String(sess.idx + 1)).replace('{total}', String(sess.rounds.length))}
        </span>
        <span className={`fl-timer-label ${sess.timeLeft <= 5 ? 'danger' : ''}`}>⏱ {sess.timeLeft}с</span>
      </div>

      {/* Timer bar */}
      <div className="fl-timer">
        <div
          className={`fl-timer-fill ${sess.timeLeft <= 5 ? 'danger' : ''}`}
          style={{ width: `${timePct}%`, transition: 'width 1s linear' }}
        />
      </div>

      {/* Definition */}
      <div className="fk-definition">
        <span className="fk-definition-label">{t('games.fk.definition_label')}</span>
        <span className="fk-definition-text">{r.definition}</span>
      </div>

      {/* Assembled slots */}
      <div className="fk-assembly">
        <div className="fk-slots">
          {r.morphemes.map((_, i) => {
            const placed = sess.assembled[i]
            return (
              <div key={i} className={`fk-slot ${placed ? 'filled' : 'empty'}`}>
                {placed ?? '?'}
              </div>
            )
          })}
        </div>
        {sess.assembled.length > 0 && (
          <button className="fl-undo-btn" onClick={undoLast}>⌫</button>
        )}
      </div>

      {/* Assembled preview */}
      {sess.assembled.length > 0 && (
        <div className="fk-preview">{sess.assembled.join('')}</div>
      )}

      {/* Available tiles */}
      <div className="fk-tiles">
        {r.tiles.map((tile, i) => (
          <button
            key={i}
            className={`fk-tile ${!sess.available[i] ? 'used' : ''}`}
            onClick={() => tapTile(i)}
            disabled={!sess.available[i]}
          >
            {tile}
          </button>
        ))}
      </div>

      <div className="fk-tap-hint">{t('games.fk.tap_hint')}</div>
    </div>
  )
}
