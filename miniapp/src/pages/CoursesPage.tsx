import { useEffect, useRef, useState } from 'react'
import {
  getContinue, getCourseDetail, getFinalQuiz, getLesson,
  getSectionCourses, getSections, finishFinalQuiz, finishLesson,
} from '../api/courses'
import type {
  ContinueInfo, CourseDetail, CourseInSection, Exercise,
  Lesson, Section,
} from '../api/courses'
import { useLang } from '../i18n/LangContext'

type Screen =
  | { type: 'sections' }
  | { type: 'section'; slug: string }
  | { type: 'course'; courseId: number }
  | { type: 'lesson_theory'; courseId: number; lesson: Lesson }
  | { type: 'lesson_ex'; courseId: number; lesson: Lesson; exIdx: number; results: ExResult[] }
  | { type: 'lesson_result'; courseId: number; lessonIdx: number; correct: number; total: number; xp: number }
  | { type: 'final_quiz'; courseId: number; exercises: Exercise[]; answers: number[]; exIdx: number }
  | { type: 'final_quiz_result'; pct: number; xp: number; medal: string }

interface ExResult {
  correct: boolean
  feedback?: string
  userAnswer: string
}

const LETTERS = ['A', 'B', 'C', 'D']

const LEVEL_COLORS: Record<string, string> = {
  A1: '#4CAF50', A2: '#8BC34A', B1: '#2196F3', B2: '#3F51B5', C1: '#9C27B0', C2: '#E91E63',
}

// ── helpers ────────────────────────────────────────────────────────────────────

function norm(s: string) {
  return s.trim().toLowerCase().replace(/[.,!?'"]/g, '').replace(/\s+/g, ' ')
}

function checkAnswer(ex: Exercise, userAnswer: string): { correct: boolean; feedback: string } {
  if (ex.type === 'choice') {
    const idx = parseInt(userAnswer)
    return { correct: idx === ex.correct, feedback: ex.options?.[ex.correct ?? 0] ?? '' }
  }
  const expected = ex.answer ?? ''
  const correct = norm(userAnswer) === norm(expected)
  return { correct, feedback: expected }
}

// ── sub-components ─────────────────────────────────────────────────────────────

function LevelBadge({ level }: { level: string }) {
  return (
    <span className="level-badge" style={{ background: LEVEL_COLORS[level] ?? '#4c52c4' }}>
      {level}
    </span>
  )
}

function ProgressBar({ pct }: { pct: number }) {
  return (
    <div className="course-progress-bar">
      <div className="course-progress-fill" style={{ width: `${pct}%` }} />
    </div>
  )
}

// ── main component ─────────────────────────────────────────────────────────────

export default function CoursesPage() {
  const { t } = useLang()
  const [screen, setScreen] = useState<Screen>({ type: 'sections' })
  const [sections, setSections] = useState<Section[] | null>(null)
  const [continueInfo, setContinueInfo] = useState<ContinueInfo | null | undefined>(undefined)
  const [sectionCourses, setSectionCourses] = useState<CourseInSection[] | null>(null)
  const [courseDetail, setCourseDetail] = useState<CourseDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const scrollRef = useRef<HTMLDivElement>(null)

  // Load sections on mount
  useEffect(() => {
    getSections().then(setSections)
    getContinue().then(setContinueInfo).catch(() => setContinueInfo(null))
  }, [])

  // Reset scroll on screen change
  useEffect(() => {
    scrollRef.current?.scrollTo(0, 0)
  }, [screen.type])

  function back() {
    if (screen.type === 'section') setScreen({ type: 'sections' })
    else if (screen.type === 'course') setScreen({ type: 'section', slug: courseDetail?.section_slug ?? '' })
    else if (screen.type === 'lesson_theory') setScreen({ type: 'course', courseId: screen.courseId })
    else if (screen.type === 'lesson_ex') setScreen({ type: 'lesson_theory', courseId: screen.courseId, lesson: screen.lesson })
    else if (screen.type === 'lesson_result') setScreen({ type: 'course', courseId: screen.courseId })
    else if (screen.type === 'final_quiz') setScreen({ type: 'course', courseId: screen.courseId })
    else if (screen.type === 'final_quiz_result') setScreen({ type: 'sections' })
  }

  async function openSection(slug: string) {
    setLoading(true)
    setSectionCourses(null)
    setScreen({ type: 'section', slug })
    const courses = await getSectionCourses(slug)
    setSectionCourses(courses)
    setLoading(false)
  }

  async function openCourse(courseId: number) {
    setLoading(true)
    setCourseDetail(null)
    setScreen({ type: 'course', courseId })
    const detail = await getCourseDetail(courseId)
    setCourseDetail(detail)
    setLoading(false)
  }

  async function openLesson(courseId: number, lessonIdx: number) {
    setError(null)
    setLoading(true)
    try {
      const lesson = await getLesson(courseId, lessonIdx)
      setScreen({ type: 'lesson_theory', courseId, lesson })
    } catch {
      setError(t('courses.lesson_err'))
    }
    setLoading(false)
  }

  async function openFinalQuiz(courseId: number) {
    setError(null)
    setLoading(true)
    try {
      const quiz = await getFinalQuiz(courseId)
      setScreen({ type: 'final_quiz', courseId, exercises: quiz.exercises, answers: Array(quiz.exercises.length).fill(-1), exIdx: 0 })
    } catch {
      setError(t('courses.quiz_err'))
    }
    setLoading(false)
  }

  async function submitLessonResult(courseId: number, lessonIdx: number, correct: number, total: number) {
    const res = await finishLesson(courseId, lessonIdx, correct, total)
    setScreen({ type: 'lesson_result', courseId, lessonIdx, correct, total, xp: res.xp })
    // Refresh course detail in background
    getCourseDetail(courseId).then(setCourseDetail)
    getSections().then(setSections)
  }

  async function submitFinalQuiz(courseId: number, correct: number, total: number) {
    const res = await finishFinalQuiz(courseId, correct, total)
    setScreen({ type: 'final_quiz_result', pct: res.pct, xp: res.xp, medal: res.medal })
    getSections().then(setSections)
  }

  // ── SECTIONS ────────────────────────────────────────────────────────────────

  if (screen.type === 'sections') {
    return (
      <div className="courses-page" ref={scrollRef}>
        <div className="courses-header">
          <div className="courses-title">{t('nav.courses')}</div>
        </div>

        {continueInfo && (
          <button className="continue-card" onClick={() => openCourse(continueInfo.course_id)}>
            <div className="continue-label">{t('courses.continue')}</div>
            <div className="continue-course">{continueInfo.course_title}</div>
            <div className="continue-meta">
              {t('courses.lesson')} {continueInfo.current_lesson + 1} / {continueInfo.total_lessons}
            </div>
            <ProgressBar pct={continueInfo.pct} />
          </button>
        )}

        {!sections ? (
          <div className="page-center">{t('loading')}</div>
        ) : (
          <div className="section-list">
            {sections.map((s) => (
              <button key={s.slug} className="section-card" onClick={() => openSection(s.slug)}>
                <div className="section-emoji">{s.emoji}</div>
                <div className="section-body">
                  <div className="section-title">{s.title}</div>
                  <div className="section-meta">
                    {s.completed_courses} / {s.total_courses} {t('courses.count')}
                    {s.pct > 0 && <span className="section-pct"> · {s.pct}%</span>}
                  </div>
                  {s.pct > 0 && <ProgressBar pct={s.pct} />}
                </div>
                <span className="section-arrow">›</span>
              </button>
            ))}
          </div>
        )}
      </div>
    )
  }

  // ── SECTION ─────────────────────────────────────────────────────────────────

  if (screen.type === 'section') {
    return (
      <div className="courses-page" ref={scrollRef}>
        <button className="back-btn-top" onClick={back}>{t('daily.back')}</button>
        {loading || !sectionCourses ? (
          <div className="page-center">{t('loading')}</div>
        ) : (
          <div className="course-list">
            {sectionCourses.map((c) => (
              <button
                key={c.id}
                className={`course-card ${!c.unlocked ? 'locked' : ''}`}
                onClick={() => c.unlocked && openCourse(c.id)}
                disabled={!c.unlocked}
              >
                <div className="course-card-top">
                  <LevelBadge level={c.level} />
                  {c.medal && <span className="course-medal">{c.medal}</span>}
                  {!c.unlocked && <span className="course-lock">🔒</span>}
                </div>
                <div className="course-title">{c.title}</div>
                {c.description && <div className="course-desc">{c.description}</div>}
                <div className="course-stats">
                  <span>{c.done_lessons} / {c.total_lessons} {t('courses.lessons')}</span>
                  {c.avg_score > 0 && <span>{c.avg_score}%</span>}
                </div>
                {c.current_idx > 0 && <ProgressBar pct={Math.round(c.done_lessons / c.total_lessons * 100)} />}
              </button>
            ))}
          </div>
        )}
      </div>
    )
  }

  // ── COURSE ──────────────────────────────────────────────────────────────────

  if (screen.type === 'course') {
    const courseId = screen.courseId
    return (
      <div className="courses-page" ref={scrollRef}>
        <button className="back-btn-top" onClick={back}>{t('daily.back')}</button>
        {loading || !courseDetail ? (
          <div className="page-center">{t('loading')}</div>
        ) : (
          <>
            {error && <div className="error-banner">{error}</div>}
            <div className="course-hero">
              <div className="course-hero-top">
                <LevelBadge level={courseDetail.level} />
                {courseDetail.medal && <span className="course-medal-big">{courseDetail.medal}</span>}
              </div>
              <div className="course-hero-title">{courseDetail.title}</div>
              {courseDetail.description && <div className="course-hero-desc">{courseDetail.description}</div>}
              {courseDetail.current_idx > 0 && (
                <div className="course-hero-progress">
                  <ProgressBar pct={Math.round(courseDetail.current_idx / courseDetail.lessons.length * 100)} />
                  <div className="course-hero-pct">
                    {courseDetail.current_idx} / {courseDetail.lessons.length} {t('courses.lessons')}
                  </div>
                </div>
              )}
            </div>

            <div className="lesson-list">
              {courseDetail.lessons.map((l) => (
                <button
                  key={l.idx}
                  className={`lesson-row ${l.status}`}
                  onClick={() => l.status !== 'locked' && openLesson(courseId, l.idx)}
                  disabled={l.status === 'locked' || loading}
                >
                  <span className="lesson-status-icon">
                    {l.status === 'done' ? '✓' : l.status === 'current' ? '▶' : '🔒'}
                  </span>
                  <div className="lesson-row-body">
                    <span className="lesson-num">{t('courses.lesson')} {l.idx + 1}</span>
                    <span className="lesson-topic">{l.topic}</span>
                  </div>
                  {l.score !== null && l.score !== undefined && (
                    <span className="lesson-score">{l.score}%</span>
                  )}
                </button>
              ))}
            </div>

            {courseDetail.all_lessons_done && (
              <div className="final-quiz-section">
                <div className="final-quiz-label">
                  {courseDetail.final_quiz_score !== null
                    ? `${t('courses.final_quiz')}: ${courseDetail.medal} ${courseDetail.final_quiz_score}%`
                    : t('courses.final_quiz')}
                </div>
                <button
                  className="primary-btn"
                  onClick={() => openFinalQuiz(courseId)}
                  disabled={loading}
                >
                  {loading ? t('loading') : courseDetail.final_quiz_score !== null ? t('courses.retry') : t('courses.start_quiz')}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    )
  }

  // ── LESSON THEORY ───────────────────────────────────────────────────────────

  if (screen.type === 'lesson_theory') {
    const { lesson, courseId } = screen
    return (
      <div className="courses-page" ref={scrollRef}>
        <button className="back-btn-top" onClick={back}>{t('daily.back')}</button>

        <div className="lesson-header">
          <div className="lesson-header-num">{t('courses.lesson')} {lesson.lesson_idx + 1} / {lesson.total_lessons}</div>
          <div className="lesson-header-topic">{lesson.topic}</div>
        </div>

        <div className="theory-card">
          <div className="theory-section-title">{t('courses.theory')}</div>
          <p className="theory-text">{lesson.theory}</p>
          {lesson.formula && (
            <div className="theory-formula">{lesson.formula}</div>
          )}
        </div>

        {lesson.examples.length > 0 && (
          <div className="examples-card">
            <div className="theory-section-title">{t('courses.examples')}</div>
            {lesson.examples.map((ex, i) => (
              <div key={i} className="example-pair">
                <div className="example-en-text">{ex.en}</div>
                <div className="example-ru-text">{ex.ru}</div>
              </div>
            ))}
          </div>
        )}

        <button
          className="primary-btn"
          onClick={() => setScreen({ type: 'lesson_ex', courseId, lesson, exIdx: 0, results: [] })}
        >
          {t('courses.start_ex')} ({lesson.exercises.length})
        </button>
      </div>
    )
  }

  // ── LESSON EXERCISES ────────────────────────────────────────────────────────

  if (screen.type === 'lesson_ex') {
    const { lesson, courseId, exIdx, results } = screen
    const ex = lesson.exercises[exIdx]
    const submitted = results[exIdx] !== undefined
    const result = results[exIdx]
    const isLast = exIdx === lesson.exercises.length - 1

    return (
      <LessonExercise
        key={exIdx}
        ex={ex}
        exIdx={exIdx}
        total={lesson.exercises.length}
        submitted={submitted}
        result={result}
        onSubmit={(userAnswer) => {
          const { correct, feedback } = checkAnswer(ex, userAnswer)
          const newResults = [...results]
          newResults[exIdx] = { correct, feedback, userAnswer }
          setScreen({ type: 'lesson_ex', courseId, lesson, exIdx, results: newResults })
        }}
        onNext={() => {
          if (isLast) {
            const totalCorrect = results.filter((r) => r?.correct).length
            submitLessonResult(courseId, lesson.lesson_idx, totalCorrect, lesson.exercises.length)
          } else {
            setScreen({ type: 'lesson_ex', courseId, lesson, exIdx: exIdx + 1, results })
          }
        }}
        isLast={isLast}
        onBack={() => {
          if (exIdx === 0) back()
          else setScreen({ type: 'lesson_ex', courseId, lesson, exIdx: exIdx - 1, results })
        }}
      />
    )
  }

  // ── LESSON RESULT ───────────────────────────────────────────────────────────

  if (screen.type === 'lesson_result') {
    const { correct, total, xp, courseId } = screen
    const pct = Math.round(correct / total * 100)
    const passed = pct >= 70
    return (
      <div className="courses-page" ref={scrollRef}>
        <div className="result-card">
          <div className="result-icon">{passed ? '🎉' : '📚'}</div>
          <div className="result-score">{correct} / {total}</div>
          <div className="result-pct">{pct}%</div>
          {xp > 0 && <span className="xp-chip">+{xp} XP</span>}
          <div className="result-msg">
            {passed ? t('courses.passed') : t('courses.failed')}
          </div>
        </div>
        <button className="primary-btn" onClick={() => setScreen({ type: 'course', courseId })}>
          {t('courses.to_course')}
        </button>
      </div>
    )
  }

  // ── FINAL QUIZ ──────────────────────────────────────────────────────────────

  if (screen.type === 'final_quiz') {
    const { courseId, exercises, answers, exIdx } = screen
    const ex = exercises[exIdx]
    const selected = answers[exIdx]
    const isLast = exIdx === exercises.length - 1

    function pickChoice(ci: number) {
      const next = [...answers]
      next[exIdx] = ci
      setScreen({ type: 'final_quiz', courseId, exercises, answers: next, exIdx })
    }

    async function submitQuiz() {
      const correct = exercises.reduce((acc, e, i) => {
        const a = answers[i]
        if (e.type === 'choice') return acc + (a === e.correct ? 1 : 0)
        return acc
      }, 0)
      submitFinalQuiz(courseId, correct, exercises.length)
    }

    return (
      <div className="courses-page" ref={scrollRef}>
        <div className="quiz-steps">
          {exercises.map((_, i) => (
            <div key={i} className={`quiz-step ${i < exIdx ? 'done' : i === exIdx ? 'active' : ''}`} />
          ))}
        </div>

        <div className="quiz-q-block">
          <div className="quiz-q-num">{t('courses.question')} {exIdx + 1} / {exercises.length}</div>
          <div className="quiz-question">{ex.prompt}</div>
          {ex.hint && <div className="quiz-hint">💡 {ex.hint}</div>}
        </div>

        {ex.type === 'choice' && ex.options && (
          <div className="quiz-choices">
            {ex.options.map((opt, ci) => (
              <button
                key={ci}
                className={`quiz-choice ${selected === ci ? 'selected' : ''}`}
                onClick={() => pickChoice(ci)}
              >
                <span className="choice-letter">{LETTERS[ci]}</span>
                <span className="choice-text">{opt}</span>
              </button>
            ))}
          </div>
        )}

        {(ex.type === 'fill' || ex.type === 'translate') && (
          <FinalQuizTextInput
            key={exIdx}
            placeholder={ex.type === 'fill' ? t('courses.fill_ph') : t('courses.translate_ph')}
            onInput={(val) => {
              const next = [...answers]
              next[exIdx] = val as unknown as number
              setScreen({ type: 'final_quiz', courseId, exercises, answers: next, exIdx })
            }}
          />
        )}

        <div className="quiz-nav">
          {exIdx === 0
            ? <button className="nav-prev" onClick={() => setScreen({ type: 'course', courseId })}>{t('daily.back')}</button>
            : <button className="nav-prev" onClick={() => setScreen({ type: 'final_quiz', courseId, exercises, answers, exIdx: exIdx - 1 })}>{t('daily.back')}</button>
          }
          {isLast
            ? <button className="nav-next primary" onClick={submitQuiz} disabled={selected === -1 && ex.type === 'choice'}>
                {t('daily.finish')}
              </button>
            : <button
                className="nav-next primary"
                onClick={() => setScreen({ type: 'final_quiz', courseId, exercises, answers, exIdx: exIdx + 1 })}
                disabled={ex.type === 'choice' && selected === -1}
              >
                {t('daily.next')}
              </button>
          }
        </div>
      </div>
    )
  }

  // ── FINAL QUIZ RESULT ───────────────────────────────────────────────────────

  if (screen.type === 'final_quiz_result') {
    const { pct, xp, medal } = screen
    return (
      <div className="courses-page" ref={scrollRef}>
        <div className="result-card">
          {medal && <div className="result-medal">{medal}</div>}
          <div className="result-pct">{pct}%</div>
          {xp > 0 && <span className="xp-chip">+{xp} XP</span>}
          <div className="result-msg">{pct >= 70 ? t('courses.done') : t('courses.failed')}</div>
        </div>
        <button className="primary-btn" onClick={() => setScreen({ type: 'sections' })}>
          {t('courses.to_sections')}
        </button>
      </div>
    )
  }

  return null
}

// ── LessonExercise component ───────────────────────────────────────────────────

function LessonExercise({
  ex, exIdx, total, submitted, result, onSubmit, onNext, isLast, onBack,
}: {
  ex: Exercise
  exIdx: number
  total: number
  submitted: boolean
  result?: ExResult
  onSubmit: (answer: string) => void
  onNext: () => void
  isLast: boolean
  onBack: () => void
}) {
  const { t } = useLang()
  const [textVal, setTextVal] = useState('')
  const [selectedChoice, setSelectedChoice] = useState<number | null>(null)

  function handleSubmit() {
    if (ex.type === 'choice') {
      if (selectedChoice === null) return
      onSubmit(String(selectedChoice))
    } else {
      if (!textVal.trim()) return
      onSubmit(textVal.trim())
    }
  }

  return (
    <div className="courses-page">
      {/* Progress dots */}
      <div className="ex-dots">
        {Array.from({ length: total }).map((_, i) => (
          <div key={i} className={`ex-dot ${i < exIdx ? 'done' : i === exIdx ? 'active' : ''}`} />
        ))}
      </div>

      <div className="ex-card">
        <div className="ex-type-label">
          {ex.type === 'choice' ? t('courses.ex_choice') : ex.type === 'fill' ? t('courses.ex_fill') : t('courses.ex_translate')}
        </div>
        <div className="ex-prompt">{ex.prompt}</div>
        {!submitted && <div className="ex-hint">💡 {ex.hint}</div>}
      </div>

      {/* Choice */}
      {ex.type === 'choice' && (
        <div className="quiz-choices">
          {(ex.options ?? []).map((opt, ci) => {
            let cls = 'quiz-choice'
            if (submitted) {
              if (ci === ex.correct) cls += ' correct'
              else if (ci === selectedChoice && ci !== ex.correct) cls += ' wrong'
            } else if (selectedChoice === ci) cls += ' selected'
            return (
              <button key={ci} className={cls} onClick={() => !submitted && setSelectedChoice(ci)} disabled={submitted}>
                <span className="choice-letter">{['A', 'B', 'C', 'D'][ci]}</span>
                <span className="choice-text">{opt}</span>
              </button>
            )
          })}
        </div>
      )}

      {/* Fill / Translate */}
      {(ex.type === 'fill' || ex.type === 'translate') && (
        <div className="ex-input-wrap">
          <input
            className={`ex-input ${submitted ? (result?.correct ? 'correct' : 'wrong') : ''}`}
            value={textVal}
            onChange={(e) => !submitted && setTextVal(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !submitted && handleSubmit()}
            placeholder={ex.type === 'fill' ? t('courses.fill_ph') : t('courses.translate_ph')}
            disabled={submitted}
            autoFocus
          />
        </div>
      )}

      {/* Feedback */}
      {submitted && result && (
        <div className={`ex-feedback ${result.correct ? 'correct' : 'wrong'}`}>
          {result.correct ? t('courses.correct') : `${t('courses.correct_is')} ${result.feedback}`}
        </div>
      )}

      {/* Nav */}
      <div className="quiz-nav">
        <button className="nav-prev" onClick={onBack}>{t('daily.back')}</button>
        {!submitted
          ? <button
              className="nav-next primary"
              onClick={handleSubmit}
              disabled={ex.type === 'choice' ? selectedChoice === null : !textVal.trim()}
            >
              {t('courses.check')}
            </button>
          : <button className="nav-next primary" onClick={onNext}>
              {isLast ? t('daily.finish') : t('daily.next')}
            </button>
        }
      </div>
    </div>
  )
}

// Simple text input tracker for final quiz text exercises
function FinalQuizTextInput({ placeholder, onInput }: { placeholder: string; onInput: (v: string) => void }) {
  return (
    <div className="ex-input-wrap">
      <input
        className="ex-input"
        placeholder={placeholder}
        onChange={(e) => onInput(e.target.value)}
        autoFocus
      />
    </div>
  )
}
