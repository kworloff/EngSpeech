import { useEffect, useRef, useState } from 'react'
import { startContraband, finishContraband } from '../api/games'
import type { ContrabandWord, GameAchievement } from '../api/games'
import Dots from '../components/Dots'
import { useLang } from '../i18n/LangContext'

type ResultType = 'caught' | 'missed' | 'false_tap' | 'passed'

interface Session {
  words: ContrabandWord[]
  idx: number
  phase: 'playing' | 'result' | 'over'
  lives: number
  caught: number
  missed: number
  falseTaps: number
  total: number
  timeLeft: number     // ms
  wordDuration: number // ms
  resultType: ResultType | null
  resultNote: string
  wordKey: number      // increments to retrigger CSS animation
  xp: number | null
  achievements: GameAchievement[]
  best: number
}

function wordDurationFor(total: number): number {
  // starts at 3500ms, -300ms every 10 words, min 1400ms
  return Math.max(1400, 3500 - Math.floor(total / 10) * 300)
}

export default function Contraband({ onExit }: { onExit: () => void }) {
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

  function startWordTimer(_duration: number) {
    clearTimer()
    timerRef.current = setInterval(() => {
      setSess((cur) => {
        if (!cur || cur.phase !== 'playing') return cur
        const newT = cur.timeLeft - 80
        if (newT <= 0) {
          clearTimer()
          onTimeout(cur)
          return cur
        }
        return { ...cur, timeLeft: newT }
      })
    }, 80)
  }

  function onTimeout(s: Session) {
    const word = s.words[s.idx]
    if (!word) { endGame(s); return }
    if (word.valid) {
      // real word passed — correct, no penalty
      showResult(s, 'passed', word.note)
    } else {
      // fake word escaped — miss
      const lives = s.lives - 1
      showResult({ ...s, lives, missed: s.missed + 1 }, 'missed', word.note)
    }
  }

  function showResult(s: Session, type: ResultType, note: string) {
    clearTimer()
    setSess({ ...s, phase: 'result', resultType: type, resultNote: note })
    setTimeout(() => advanceWord(s, type), type === 'passed' ? 350 : 800)
  }

  function advanceWord(_s: Session, _type: ResultType) {
    // re-read from ref to get latest lives after showResult
    const cur = sessRef.current
    if (!cur) return
    if (cur.lives <= 0) { endGame(cur); return }

    const nextIdx = cur.idx + 1
    if (nextIdx >= cur.words.length) { endGame(cur); return }

    const duration = wordDurationFor(cur.total)
    const next: Session = {
      ...cur,
      idx: nextIdx,
      phase: 'playing',
      timeLeft: duration,
      wordDuration: duration,
      resultType: null,
      resultNote: '',
      wordKey: cur.wordKey + 1,
    }
    setSess(next)
    startWordTimer(duration)
  }

  function tapWord() {
    const s = sessRef.current
    if (!s || s.phase !== 'playing') return
    clearTimer()
    const word = s.words[s.idx]
    if (!word.valid) {
      // fake word — correct arrest
      showResult({ ...s, caught: s.caught + 1, total: s.total + 1 }, 'caught', word.note)
    } else {
      // real word — false accusation
      const lives = s.lives - 1
      showResult({ ...s, lives, falseTaps: s.falseTaps + 1, total: s.total + 1 }, 'false_tap', word.note)
    }
  }

  async function newGame() {
    setLoading(true)
    clearTimer()
    try {
      const d = await startContraband()
      const duration = wordDurationFor(0)
      const s: Session = {
        words: d.words, idx: 0, phase: 'playing',
        lives: 3, caught: 0, missed: 0, falseTaps: 0, total: 0,
        timeLeft: duration, wordDuration: duration,
        resultType: null, resultNote: '', wordKey: 0,
        xp: null, achievements: [], best: 0,
      }
      setSess(s)
      startWordTimer(duration)
    } catch {
      setLoading(false)
    } finally {
      setLoading(false)
    }
  }

  async function endGame(s: Session) {
    clearTimer()
    setSess({ ...s, phase: 'over' })
    const res = await finishContraband(s.caught, s.missed, s.falseTaps)
      .catch(() => ({ xp: 0, achievements: [], best: 0 }))
    setSess((cur) => cur ? { ...cur, xp: res.xp, achievements: res.achievements, best: res.best } : cur)
  }

  // ── Intro ──
  if (!sess) {
    return (
      <div className="mf-intro">
        <div className="mf-intro-icon">🕵️</div>
        <div className="mf-intro-title">{t('games.cb.title')}</div>
        <div className="mf-intro-text" style={{ whiteSpace: 'pre-line' }}>
          {t('games.cb.intro')}
        </div>
        <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
          {loading ? <Dots /> : t('games.cb.start')}
        </button>
        {loading && <div className="gp-gen-hint">{t('games.cb.ai_gen')}</div>}
        <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
      </div>
    )
  }

  // ── Game over ──
  if (sess.phase === 'over') {
    return (
      <div className="gp-result-wrap">
        <div className="mf-result lose">
          <div className="mf-result-title">{t('games.cb.end.title')}</div>
          <div className="mf-result-stats">
            {t('games.cb.stats')
              .replace('{caught}', String(sess.caught))
              .replace('{missed}', String(sess.missed))
              .replace('{false}', String(sess.falseTaps))}
          </div>
          {sess.best > 0 && (
            <div className="mf-result-stats">{t('games.cb.record').replace('{n}', String(sess.best))}</div>
          )}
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
          {sess.xp === null && <div className="gp-gen-hint">{t('games.cb.saving')}</div>}
          <button className="tool-submit-btn" onClick={newGame} disabled={loading}>
            {loading ? <Dots /> : t('games.cb.again')}
          </button>
          <button className="mf-back" onClick={onExit}>{t('games.back')}</button>
        </div>
      </div>
    )
  }

  const word = sess.words[sess.idx]
  const timePct = Math.max(0, (sess.timeLeft / sess.wordDuration) * 100)
  const isResult = sess.phase === 'result'
  const rt = sess.resultType

  const cardClass = isResult
    ? rt === 'caught' ? 'cb-card caught'
    : rt === 'passed' ? 'cb-card passed'
    : 'cb-card wrong'
    : 'cb-card'

  return (
    <div className="cb-game">
      {/* Status */}
      <div className="fl-top-bar">
        <span>{'❤️'.repeat(sess.lives)}{'🖤'.repeat(Math.max(0, 3 - sess.lives))}</span>
        <span className="mf-level-badge">🎯 {sess.caught}</span>
        <span className="fl-timer-label">{Math.ceil(sess.timeLeft / 1000)}с</span>
      </div>

      {/* Timer bar */}
      <div className="fl-timer">
        <div
          className={`fl-timer-fill ${timePct < 30 ? 'danger' : ''}`}
          style={{ width: `${timePct}%`, transition: isResult ? 'none' : 'width 0.08s linear' }}
        />
      </div>

      {/* Word card */}
      <button
        key={sess.wordKey}
        className={cardClass}
        onClick={tapWord}
        disabled={isResult}
      >
        <span className="cb-word">{word?.word}</span>
        {isResult && (
          <span className="cb-result-icon">
            {rt === 'caught' ? '✅' : rt === 'passed' ? '👍' : '❌'}
          </span>
        )}
      </button>

      {/* Result feedback */}
      {isResult && sess.resultNote && (
        <div className={`cb-note ${rt === 'caught' || rt === 'passed' ? 'ok' : 'miss'}`}>
          {rt === 'caught' && <><b>{t('games.cb.verdict.caught')}</b> — </>}
          {rt === 'missed' && <><b>{t('games.cb.verdict.missed')}</b> — </>}
          {rt === 'false_tap' && <><b>{t('games.cb.verdict.false')}</b> — </>}
          {rt === 'passed' && null}
          {sess.resultNote}
        </div>
      )}

      {/* Instruction */}
      {!isResult && (
        <div className="cb-hint">{t('games.cb.tap_hint')}</div>
      )}
    </div>
  )
}
