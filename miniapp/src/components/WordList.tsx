import { useEffect, useRef, useState } from 'react'
import { addWord, deleteWord, getAllWords, getVocabStats } from '../api/vocab'
import type { Word, VocabStats } from '../api/vocab'

function speak(text: string) {
  try {
    const u = new SpeechSynthesisUtterance(text)
    u.lang = 'en-US'
    u.rate = 0.9
    speechSynthesis.cancel()
    speechSynthesis.speak(u)
  } catch {}
}

const SpeakerIcon = (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M11 5 6 9H3v6h3l5 4V5Z" />
    <path d="M15.5 8.5a5 5 0 0 1 0 7" />
    <path d="M18.5 5.5a9 9 0 0 1 0 13" />
  </svg>
)

const TrashIcon = (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 6h18" />
    <path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2" />
    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
  </svg>
)

export default function WordList() {
  const [words, setWords] = useState<Word[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [query, setQuery] = useState('')
  const [stats, setStats] = useState<VocabStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [adding, setAdding] = useState(false)
  const [newWord, setNewWord] = useState('')
  const [error, setError] = useState<string | null>(null)
  const searchTimer = useRef<number>(0)

  async function load(p: number, q: string, append = false) {
    const data = await getAllWords(p, q)
    setWords((prev) => (append ? [...prev, ...data.words] : data.words))
    setTotal(data.total)
    setPage(p)
    setLoading(false)
  }

  useEffect(() => {
    load(1, '')
    getVocabStats().then(setStats).catch(() => {})
  }, [])

  function handleSearch(q: string) {
    setQuery(q)
    window.clearTimeout(searchTimer.current)
    searchTimer.current = window.setTimeout(() => load(1, q), 350)
  }

  async function handleAdd() {
    const w = newWord.trim()
    if (!w || adding) return
    setAdding(true)
    setError(null)
    try {
      const created = await addWord(w)
      setWords((prev) => [created, ...prev])
      setTotal((t) => t + 1)
      setNewWord('')
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? 'Не удалось добавить слово')
    } finally {
      setAdding(false)
    }
  }

  async function handleDelete(id: number) {
    await deleteWord(id)
    setWords((prev) => prev.filter((w) => w.id !== id))
    setTotal((t) => t - 1)
  }

  if (loading) return <div className="page-center">Загрузка...</div>

  return (
    <div className="word-list">
      {stats && stats.total > 0 && (
        <div className="vocab-stats">
          <span><b>{stats.learned}</b> выучено</span>
          <span><b>{stats.learning}</b> учу</span>
          <span><b>{stats.new}</b> новых</span>
        </div>
      )}

      <div className="add-row">
        <input
          className="word-input"
          placeholder="Добавить слово…"
          value={newWord}
          onChange={(e) => setNewWord(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleAdd()}
          maxLength={100}
        />
        <button className="add-btn" onClick={handleAdd} disabled={adding}>
          {adding ? '…' : '+'}
        </button>
      </div>
      {error && <div className="add-error">{error}</div>}

      <input
        className="word-input"
        placeholder="Поиск"
        value={query}
        onChange={(e) => handleSearch(e.target.value)}
      />

      {words.length === 0 && (
        <div className="list-empty">{query ? 'Ничего не найдено' : 'Словарь пуст — добавь первое слово'}</div>
      )}

      {words.map((w) => (
        <div key={w.id} className="word-row">
          <button className="row-speak" onClick={() => speak(w.word)} aria-label="Озвучить">
            {SpeakerIcon}
          </button>
          <div className="row-main">
            <div className="row-word">{w.word}</div>
            <div className="row-translation">{w.translation}</div>
          </div>
          <button className="row-delete" onClick={() => handleDelete(w.id)} aria-label="Удалить">
            {TrashIcon}
          </button>
        </div>
      ))}

      {words.length < total && (
        <button className="load-more" onClick={() => load(page + 1, query, true)}>
          Показать ещё ({total - words.length})
        </button>
      )}
    </div>
  )
}
