import { useEffect, useState } from 'react'
import { getProgress } from '../api/progress'
import type { Progress } from '../api/progress'
import SettingsSheet from '../components/SettingsSheet'

const PLAN_LABELS: Record<string, string> = {
  free: 'Free',
  basic: 'Basic',
  pro: 'Pro',
  premium: 'Premium',
}

const GearIcon = (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
  </svg>
)

export default function ProgressPage() {
  const [data, setData] = useState<Progress | null>(null)
  const [loading, setLoading] = useState(true)
  const [settingsOpen, setSettingsOpen] = useState(false)

  useEffect(() => {
    getProgress()
      .then((p) => { setData(p); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  if (loading) return <div className="page-center">Загрузка...</div>
  if (!data) return <div className="page-center">Ошибка загрузки</div>

  const maxXp = Math.max(...data.xp_history.map((h) => h.xp), 1)

  return (
    <>
      <div className="progress-page">
        {/* Header row: name + settings */}
        <div className="progress-header">
          <div>
            <div className="progress-name">{data.first_name}</div>
            <div className="progress-sub">{data.level} · {PLAN_LABELS[data.subscription] ?? data.subscription}</div>
          </div>
          <button className="settings-btn" onClick={() => setSettingsOpen(true)} aria-label="Настройки">
            {GearIcon}
          </button>
        </div>

        {/* XP */}
        <div className="level-card">
          <div className="level-badge">{data.level}</div>
          <div className="level-info">
            <div className="level-xp">{data.xp.toLocaleString('ru')} XP</div>
            <div className="level-plan">{PLAN_LABELS[data.subscription] ?? data.subscription}</div>
          </div>
        </div>

        {/* Stats */}
        <div className="stats-row">
          <div className="stat-card">
            <div className="stat-value">{data.streak}</div>
            <div className="stat-label">дней стрик</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">{data.word_count}</div>
            <div className="stat-label">слов в словаре</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">{data.due_count}</div>
            <div className="stat-label">к повторению</div>
          </div>
        </div>

        {/* XP chart */}
        {data.xp_history.length > 0 && (
          <div className="chart-card">
            <div className="chart-title">XP за 7 дней</div>
            <div className="chart-bars">
              {data.xp_history.slice(-7).map((h) => (
                <div key={h.date} className="chart-bar-wrap">
                  <div
                    className={`chart-bar ${h.xp === 0 ? 'empty' : ''}`}
                    style={{ height: `${Math.max(Math.round((h.xp / maxXp) * 80), 4)}px` }}
                  />
                  <div className="chart-date">{h.date.slice(5)}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Weak topics */}
        {data.weak_topics.length > 0 && (
          <div className="weak-card">
            <div className="weak-title">Слабые темы</div>
            <div className="weak-tags">
              {data.weak_topics.map((t) => (
                <span key={t} className="weak-tag">{t}</span>
              ))}
            </div>
          </div>
        )}
      </div>

      <SettingsSheet open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </>
  )
}
