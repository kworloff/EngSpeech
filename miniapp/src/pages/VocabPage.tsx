import { useEffect, useState } from 'react'
import { getDueWords, reviewWord } from '../api/vocab'
import type { Word } from '../api/vocab'

type SwipeDir = 'left' | 'right' | null

export default function VocabPage() {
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
      .catch(async (e) => {
        // Try debug endpoint to show tg_id info
        try {
          const { data } = await import('axios').then(m => m.default.get('/api/debug/me', {
            headers: { 'X-Telegram-Init-Data': (window as any).Telegram?.WebApp?.initData ?? '' }
          }))
          setError(`${e?.response?.data?.detail ?? 'Ошибка'} | tg_id=${data.tg_id} found=${data.user_found}`)
        } catch {
          setError(e?.response?.data?.detail ?? 'Ошибка загрузки')
        }
        setLoading(false)
      })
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

  if (loading) return <div className="page-center">Загрузка...</div>
  if (error) return <div className="page-center" style={{color:'#e05252'}}>⚠️ {error}</div>

  if (!words.length || done) {
    return (
      <div className="page-center">
        <div className="done-icon">🎉</div>
        <h2>Все карточки пройдены!</h2>
        <p>Возвращайся завтра — новые слова уже ждут.</p>
      </div>
    )
  }

  return (
    <div className="vocab-page">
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
          ✗ Не знал
        </button>
        <button className="btn-yes" onClick={() => handleReview(true)}>
          ✓ Знал
        </button>
      </div>
    </div>
  )
}
