import { useEffect, useState } from 'react'
import { getDueWords, reviewWord } from '../api/vocab'
import type { Word } from '../api/vocab'
import WordList from '../components/WordList'

type SwipeDir = 'left' | 'right' | null
type Tab = 'review' | 'all'

function speak(text: string) {
  try {
    const u = new SpeechSynthesisUtterance(text)
    u.lang = 'en-US'
    u.rate = 0.9
    speechSynthesis.cancel()
    speechSynthesis.speak(u)
  } catch {}
}

export default function VocabPage() {
  const [tab, setTab] = useState<Tab>('review')
  const [words, setWords] = useState<Word[]>([])
  const [idx, setIdx] = useState(0)
  const [flipped, setFlipped] = useState(false)
  const [swipe, setSwipe] = useState<SwipeDir>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)

  useEffect(() => {
    getDueWords()
      .then((w) => { setWords(w); setLoading(false) })
      .catch((e) => { setError(e?.response?.data?.detail ?? 'Ошибка загрузки'); setLoading(false) })
  }, [])

  const current = words[idx]

  async function handleReview(knew: boolean) {
    if (!current) return
    setSwipe(knew ? 'right' : 'left')
    await reviewWord(current.id, knew)
    setTimeout(() => {
      setSwipe(null)
      setFlipped(false)
      if (idx + 1 >= words.length) {
        setDone(true)
      } else {
        setIdx((i) => i + 1)
      }
    }, 350)
  }

  const tabs = (
    <div className="tabs">
      <button className={tab === 'review' ? 'tab active' : 'tab'} onClick={() => setTab('review')}>
        Повторение
      </button>
      <button className={tab === 'all' ? 'tab active' : 'tab'} onClick={() => setTab('all')}>
        Все слова
      </button>
    </div>
  )

  if (tab === 'all') {
    return (
      <div className="vocab-page scrollable">
        {tabs}
        <WordList />
      </div>
    )
  }

  if (loading) return <div className="vocab-page">{tabs}<div className="page-center">Загрузка...</div></div>
  if (error) return <div className="vocab-page">{tabs}<div className="page-center" style={{color:'var(--danger)'}}>{error}</div></div>

  if (!words.length || done) {
    return (
      <div className="vocab-page">
        {tabs}
        <div className="page-center">
          <div className="done-icon">🎉</div>
          <h2>Все карточки пройдены!</h2>
          <p>Возвращайся завтра — новые слова уже ждут.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="vocab-page">
      {tabs}

      <div className="vocab-header">
        <span className="vocab-count">{idx + 1} / {words.length}</span>
        <span className="vocab-label">к повторению</span>
      </div>

      <div
        className={`card-wrap ${swipe === 'right' ? 'swipe-right' : ''} ${swipe === 'left' ? 'swipe-left' : ''}`}
        onClick={() => setFlipped((f) => !f)}
      >
        <div className={`card ${flipped ? 'flipped' : ''}`}>
          <div className="card-front">
            <div className="card-word">{current.word}</div>
            {current.transcription && (
              <div className="card-transcription">{current.transcription}</div>
            )}
            <button
              className="card-speak"
              onClick={(e) => { e.stopPropagation(); speak(current.word) }}
              aria-label="Озвучить"
            >
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d="M11 5 6 9H3v6h3l5 4V5Z" />
                <path d="M15.5 8.5a5 5 0 0 1 0 7" />
                <path d="M18.5 5.5a9 9 0 0 1 0 13" />
              </svg>
            </button>
            <div className="card-hint">нажми чтобы перевернуть</div>
          </div>
          <div className="card-back">
            <div className="card-translation">{current.translation}</div>
            {current.examples?.[0] && (
              <div className="card-example">"{current.examples[0]}"</div>
            )}
          </div>
        </div>
      </div>

      <div className="vocab-actions">
        <button className="btn-no" onClick={() => handleReview(false)}>
          Не знал
        </button>
        <button className="btn-yes" onClick={() => handleReview(true)}>
          Знал
        </button>
      </div>
    </div>
  )
}
