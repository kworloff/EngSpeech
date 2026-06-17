import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Logo from '../components/Logo'
import Dots from '../components/Dots'
import { useLang } from '../i18n/LangContext'
import { getWeeklyPlan } from '../api/progress'
import {
  getDailyStatus,
  getWordOfDay, getPhraseOfDay,
  startQuiz, finishQuiz,
  startCheckin, submitCheckin,
} from '../api/daily'
import type {
  DailyStatus, WordOfDay, PhraseOfDay,
  QuizQuestion, QuizFinishRes,
  CheckinStart, CheckinSubmitRes,
} from '../api/daily'

type Screen =
  | { type: 'home' }
  | { type: 'word'; data: WordOfDay }
  | { type: 'phrase'; data: PhraseOfDay }
  | { type: 'quiz'; questions: QuizQuestion[]; answers: (number | null)[]; idx: number }
  | { type: 'quiz_result'; data: QuizFinishRes }
  | { type: 'checkin'; data: CheckinStart; answers: string[]; idx: number; loading: boolean }
  | { type: 'checkin_result'; data: CheckinSubmitRes }

function XpChip({ xp }: { xp: number }) {
  return <span className="xp-chip">+{xp} XP</span>
}

function TaskCard({
  icon, title, subtitle, done, onClick, loading,
}: {
  icon: string; title: string; subtitle: string; done: boolean; onClick: () => void; loading: boolean
}) {
  return (
    <button className={`task-card ${done ? 'done' : ''}`} onClick={onClick} disabled={done || loading}>
      <span className="task-icon">{icon}</span>
      <div className="task-body">
        <div className="task-title">{title}</div>
        <div className="task-sub">{subtitle}</div>
      </div>
      {done
        ? <span className="task-check">✓</span>
        : <span className="task-arrow">{loading ? <Dots /> : '›'}</span>}
    </button>
  )
}

export default function DailyPage() {
  const [status, setStatus] = useState<DailyStatus | null>(null)
  const [screen, setScreen] = useState<Screen>({ type: 'home' })
  const [busy, setBusy] = useState<string | null>(null)
  const [weeklyPlan, setWeeklyPlan] = useState<string | null>(null)
  const [planLoading, setPlanLoading] = useState(false)
  const [planOpen, setPlanOpen] = useState(false)
  const navigate = useNavigate()
  const { t } = useLang()

  async function reload() {
    const s = await getDailyStatus()
    setStatus(s)
  }

  async function loadPlan() {
    if (planLoading || weeklyPlan) { setPlanOpen(true); return }
    setPlanLoading(true)
    setPlanOpen(true)
    try {
      const { text } = await getWeeklyPlan()
      setWeeklyPlan(text)
    } catch {
      setWeeklyPlan('Не удалось загрузить план.')
    } finally {
      setPlanLoading(false)
    }
  }

  useEffect(() => { reload() }, [])

  if (!status) return <div className="page-center">{t('loading')}</div>

  const done = new Set(status.done)

  // ── Handlers ──────────────────────────────────────────────────────────────

  async function openWord() {
    setBusy('word')
    const data = await getWordOfDay()
    await reload()
    setBusy(null)
    setScreen({ type: 'word', data })
  }

  async function openPhrase() {
    setBusy('phrase')
    const data = await getPhraseOfDay()
    await reload()
    setBusy(null)
    setScreen({ type: 'phrase', data })
  }

  async function openQuiz() {
    setBusy('quiz')
    const data = await startQuiz()
    setBusy(null)
    if (data.already_done || !data.questions) return
    setScreen({ type: 'quiz', questions: data.questions, answers: Array(data.questions.length).fill(null), idx: 0 })
  }

  async function openCheckin() {
    setBusy('checkin')
    const data = await startCheckin()
    setBusy(null)
    if (data.already_done) return
    setScreen({ type: 'checkin', data, answers: [], idx: 0, loading: false })
  }

  // ── Home ──────────────────────────────────────────────────────────────────

  if (screen.type === 'home') {
    const allDone = done.has('word') && done.has('phrase') && done.has('quiz') && status.checkin_done
    return (
      <div className="daily-page">
        <div className="daily-header">
          <div className="daily-logo-row">
            <Logo size={28} />
            <span className="daily-brand"><b>Eng</b>Speech</span>
          </div>
          {status.streak > 0 && (
            <div className="daily-streak">🔥 {status.streak} дн.</div>
          )}
        </div>
        <div className="daily-title">{t('daily.title')}</div>

        {status.checkin_streak > 0 && (
          <div className="checkin-streak-bar">
            Чек-ин стрик: <b>{status.checkin_streak}</b> {pluralDays(status.checkin_streak)}
          </div>
        )}

        {allDone && (
          <div className="all-done-banner">
            Все задания выполнены! Возвращайся завтра.
          </div>
        )}

        <div className="task-list">
          <TaskCard
            icon="📖" title={t('daily.task.word')} subtitle="+3 XP"
            done={done.has('word')} loading={busy === 'word'} onClick={openWord}
          />
          <TaskCard
            icon="💬" title={t('daily.task.phrase')} subtitle="+2 XP"
            done={done.has('phrase')} loading={busy === 'phrase'} onClick={openPhrase}
          />
          <TaskCard
            icon="🧠" title={t('daily.task.quiz')} subtitle={t('daily.quiz.questions')}
            done={done.has('quiz')} loading={busy === 'quiz'} onClick={openQuiz}
          />
          <TaskCard
            icon="🎯" title={t('daily.task.checkin')} subtitle={`${t('daily.checkin.xp')} · ${status.checkin_topic ?? 'General English'}`}
            done={status.checkin_done} loading={busy === 'checkin'} onClick={openCheckin}
          />
        </div>

        {/* Weekly plan */}
        <div className="weekly-plan-card" onClick={loadPlan}>
          <div className="weekly-plan-header">
            <span>{t('daily.weekly_plan')}</span>
            <span style={{ fontSize: 12, color: 'var(--hint)' }}>{planOpen ? '▲' : '▼'}</span>
          </div>
          {planOpen && (
            <div className="weekly-plan-body">
              {planLoading
                ? <div style={{ color: 'var(--hint)', fontSize: 13 }}>{t('daily.plan_loading')}</div>
                : <div
                    className="weekly-plan-text"
                    dangerouslySetInnerHTML={{ __html: (weeklyPlan || '')
                      .replace(/\*\*(.*?)\*\*/g, '<b>$1</b>')
                      .replace(/\n/g, '<br/>') }}
                  />
              }
            </div>
          )}
          {!planOpen && !weeklyPlan && (
            <div style={{ fontSize: 12, color: 'var(--hint)', marginTop: 4 }}>
              {t('daily.plan_generate')} →
            </div>
          )}
        </div>

        <div className="shortcut-row">
          <button className="vocab-shortcut" onClick={() => navigate('/vocab')}>
            <span>📚</span>
            <span>{t('daily.flashcards')}</span>
          </button>
          <button className="vocab-shortcut" onClick={() => navigate('/games')}>
            <span>🎲</span>
            <span>{t('daily.games')}</span>
          </button>
        </div>
      </div>
    )
  }

  // ── Word ──────────────────────────────────────────────────────────────────

  if (screen.type === 'word') {
    const d = screen.data
    return (
      <div className="daily-page">
        <div className="content-card">
          <div className="content-label">Слово дня</div>
          {d.already_done ? (
            <p className="already-done">Уже получено сегодня. Возвращайся завтра!</p>
          ) : <>
            <div className="word-big">{d.word}</div>
            <div className="word-trans-small">{d.transcription}</div>
            <div className="word-meaning">{d.translation}</div>
            <div className="content-divider" />
            <div className="example-en">"{d.example}"</div>
            <div className="example-ru">{d.example_ru}</div>
            {d.tip && <div className="tip-box">💡 {d.tip}</div>}
            <XpChip xp={d.xp} />
          </>}
        </div>
        <button className="back-btn-bottom" onClick={() => setScreen({ type: 'home' })}>← Назад</button>
      </div>
    )
  }

  // ── Phrase ────────────────────────────────────────────────────────────────

  if (screen.type === 'phrase') {
    const d = screen.data
    return (
      <div className="daily-page">
        <div className="content-card">
          <div className="content-label">Фраза дня</div>
          {d.already_done ? (
            <p className="already-done">Уже получено сегодня. Возвращайся завтра!</p>
          ) : <>
            <div className="word-big">{d.phrase}</div>
            <div className="word-meaning">{d.meaning}</div>
            <div className="content-divider" />
            <div className="example-en">"{d.example}"</div>
            <div className="example-ru">{d.russian}</div>
            <XpChip xp={d.xp} />
          </>}
        </div>
        <button className="back-btn-bottom" onClick={() => setScreen({ type: 'home' })}>← Назад</button>
      </div>
    )
  }

  // ── Quiz ──────────────────────────────────────────────────────────────────

  if (screen.type === 'quiz') {
    const { questions, answers, idx } = screen
    const q = questions[idx]
    const selected = answers[idx]
    const LETTERS = ['A', 'B', 'C', 'D']

    function pick(ci: number) {
      const next = [...answers]
      next[idx] = ci
      setScreen({ type: 'quiz', questions, answers: next, idx })
    }

    async function submit() {
      const payload = answers.map((a, i) => ({ question_idx: i, choice_idx: a ?? 0 }))
      setBusy('quiz_finish')
      try {
        const res = await finishQuiz(payload)
        await reload()
        setScreen({ type: 'quiz_result', data: res })
      } catch {
        setScreen({ type: 'home' })
      } finally {
        setBusy(null)
      }
    }

    const isLast = idx === questions.length - 1

    return (
      <div className="daily-page">
        {/* Progress */}
        <div className="quiz-steps">
          {questions.map((_, i) => (
            <div key={i} className={`quiz-step ${i < idx ? 'done' : i === idx ? 'active' : ''}`} />
          ))}
        </div>

        {/* Question */}
        <div className="quiz-q-block">
          <div className="quiz-q-num">Вопрос {idx + 1} / {questions.length}</div>
          <div className="quiz-question">{q.q}</div>
        </div>

        {/* Choices */}
        <div className="quiz-choices">
          {q.choices.map((c, ci) => (
            <button
              key={ci}
              className={`quiz-choice ${selected === ci ? 'selected' : ''}`}
              onClick={() => pick(ci)}
            >
              <span className="choice-letter">{LETTERS[ci]}</span>
              <span className="choice-text">{c}</span>
            </button>
          ))}
        </div>

        {/* Nav */}
        <div className="quiz-nav">
          {idx === 0
            ? <button className="nav-prev" onClick={() => setScreen({ type: 'home' })}>← Назад</button>
            : <button className="nav-prev" onClick={() => setScreen({ type: 'quiz', questions, answers, idx: idx - 1 })}>← Назад</button>
          }
          {isLast
            ? <button className="nav-next primary" onClick={submit} disabled={selected === null || busy === 'quiz_finish'}>
                {busy === 'quiz_finish' ? <Dots /> : t('daily.finish')}
              </button>
            : <button className="nav-next primary" onClick={() => setScreen({ type: 'quiz', questions, answers, idx: idx + 1 })} disabled={selected === null}>
                Далее
              </button>}
        </div>
      </div>
    )
  }

  // ── Quiz result ───────────────────────────────────────────────────────────

  if (screen.type === 'quiz_result') {
    const d = screen.data
    return (
      <div className="daily-page">
        <div className="content-card">
          <div className="content-label">Результат квиза</div>
          <div className="quiz-score">{d.correct} / {d.total}</div>
          <XpChip xp={d.xp} />
          <div className="content-divider" />
          {d.results.map((r, i) => (
            <div key={i} className={`quiz-result-row ${r.correct ? 'correct' : 'wrong'}`}>
              <span className="result-icon">{r.correct ? '✓' : '✗'}</span>
              <span className="result-explanation" dangerouslySetInnerHTML={{ __html: r.explanation }} />
            </div>
          ))}
          <button className="primary-btn" onClick={() => setScreen({ type: 'home' })}>Готово</button>
        </div>
      </div>
    )
  }

  // ── Checkin ───────────────────────────────────────────────────────────────

  if (screen.type === 'checkin') {
    const { data, answers, idx, loading } = screen
    const questions = data.questions ?? []
    const isLast = idx === questions.length - 1
    const currentAnswer = answers[idx] ?? ''

    async function next() {
      if (isLast) {
        setScreen({ type: 'checkin', data, answers, idx, loading: true })
        try {
          const res = await submitCheckin(answers)
          await reload()
          setScreen({ type: 'checkin_result', data: res })
        } catch {
          setScreen({ type: 'home' })
        }
      } else {
        setScreen({ type: 'checkin', data, answers, idx: idx + 1, loading: false })
      }
    }

    return (
      <div className="daily-page">
        <div className="quiz-progress">
          {questions.map((_, i) => (
            <div key={i} className={`quiz-dot ${i < idx ? 'done' : i === idx ? 'active' : ''}`} />
          ))}
        </div>
        <div className="content-card">
          <div className="content-label">Чек-ин · {data.topic}</div>
          <div className="checkin-question">{questions[idx]}</div>
          <textarea
            className="checkin-answer"
            placeholder="Напиши ответ на английском…"
            value={currentAnswer}
            rows={4}
            onChange={(e) => {
              const next = [...answers]
              next[idx] = e.target.value
              setScreen({ type: 'checkin', data, answers: next, idx, loading: false })
            }}
          />
        </div>
        <div className="quiz-nav">
          {idx === 0
            ? <button className="nav-prev" onClick={() => setScreen({ type: 'home' })}>← Назад</button>
            : <button className="nav-prev" onClick={() => setScreen({ type: 'checkin', data, answers, idx: idx - 1, loading: false })}>← Назад</button>
          }
          <button
            className="nav-next primary"
            onClick={next}
            disabled={!currentAnswer.trim() || loading}
          >
            {loading ? <Dots /> : isLast ? t('daily.submit') : t('daily.next')}
          </button>
        </div>
      </div>
    )
  }

  // ── Checkin result ────────────────────────────────────────────────────────

  if (screen.type === 'checkin_result') {
    const d = screen.data
    return (
      <div className="daily-page">
        <div className="content-card" style={{ textAlign: 'center', paddingBottom: 8 }}>
          <div className="content-label">Чек-ин завершён</div>
          <div className="quiz-score">🔥 {d.streak} {pluralDays(d.streak)}</div>
          <XpChip xp={d.xp} />
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {d.feedbacks?.map((fb, i) => (
            <div key={i} className="checkin-fb">
              <div className="fb-num">Вопрос {i + 1}</div>
              <div className="fb-q">{fb.question}</div>
              <div className="fb-a">{fb.answer}</div>
              <div className="fb-feedback" dangerouslySetInnerHTML={{ __html: fb.feedback }} />
            </div>
          ))}
        </div>

        <button className="primary-btn" onClick={() => setScreen({ type: 'home' })}>Готово</button>
      </div>
    )
  }

  return null
}

function pluralDays(n: number) {
  if (n % 10 === 1 && n % 100 !== 11) return 'день'
  if ([2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100)) return 'дня'
  return 'дней'
}
