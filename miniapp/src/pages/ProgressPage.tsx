import { useEffect, useState } from 'react'
import { getProgress } from '../api/progress'
import type { Progress } from '../api/progress'

const PLAN_LABELS: Record<string, string> = {
  free: 'Free',
  basic: 'Basic',
  pro: 'Pro',
  premium: 'Premium',
}

export default function ProgressPage() {
  const [data, setData] = useState<Progress | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getProgress()
      .then((p) => { setData(p); setLoading(false) })
      .catch((e) => { setData(null); setLoading(false); console.error(e) })
  }, [])

  if (loading) return <div className="page-center">Загрузка...</div>
  if (!data) return <div className="page-center">Ошибка загрузки</div>

  const maxXp = Math.max(...(data.xp_history.map((h) => h.xp)), 1)

  return (
    <div className="progress-page">
      <div className="level-card">
        <div className="level-badge">{data.level}</div>
        <div className="level-info">
          <div className="level-xp">{data.xp.toLocaleString('ru')} XP</div>
          <div className="level-plan">{PLAN_LABELS[data.subscription] ?? data.subscription}</div>
        </div>
      </div>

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
  )
}
