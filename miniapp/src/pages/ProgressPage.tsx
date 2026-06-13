import { useEffect, useState } from 'react'
import { getProgress } from '../api/progress'
import type { Progress } from '../api/progress'
import PlansPage from './PlansPage'
import { useLang } from '../i18n/LangContext'

const PLAN_LABELS: Record<string, string> = {
  free: 'Free', basic: 'Basic', pro: 'Pro', premium: 'Premium',
}

export default function ProgressPage() {
  const { t } = useLang()
  const [data, setData] = useState<Progress | null>(null)
  const [loading, setLoading] = useState(true)
  const [showPlans, setShowPlans] = useState(false)

  useEffect(() => {
    getProgress()
      .then((p) => { setData(p); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  if (loading) return <div className="page-center">{t('loading')}</div>
  if (!data) return <div className="page-center">{t('error_load')}</div>

  if (showPlans) return <PlansPage onBack={() => setShowPlans(false)} />

  const maxXp = Math.max(...data.xp_history.map((h) => h.xp), 1)

  return (
    <>
      <div className="progress-page">

        {/* Hero profile card */}
        <div className="profile-hero">
          <div className="profile-top">
            <div className="profile-avatar">{data.level}</div>
            <div className="profile-info">
              <div className="profile-name">{data.first_name}</div>
              <div className="profile-meta">
                <span className="profile-xp">{data.xp.toLocaleString('ru')} XP</span>
                <span className="profile-dot">·</span>
                <button className="profile-plan-btn" onClick={() => setShowPlans(true)}>
                  {PLAN_LABELS[data.subscription] ?? data.subscription}
                  {data.subscription === 'free' && <span className="profile-plan-upgrade"> ↑</span>}
                </button>
              </div>
            </div>
          </div>

          {data.next_level && (
            <div className="level-progress">
              <div className="lp-bar">
                <div
                  className="lp-fill"
                  style={{ width: `${Math.min(100, Math.round((data.xp_in_level / data.xp_to_next) * 100))}%` }}
                />
              </div>
              <div className="lp-label">
                <span>{data.xp_in_level} / {data.xp_to_next} XP</span>
                <span>→ {data.next_level}</span>
              </div>
            </div>
          )}
        </div>

        {/* Plans CTA */}
        {data.subscription === 'free' ? (
          <button className="plans-cta-banner" onClick={() => setShowPlans(true)}>
            <span>{t('progress.try_pro')}</span>
            <span className="plans-cta-arrow">→</span>
          </button>
        ) : (
          <button className="plans-cta-quiet" onClick={() => setShowPlans(true)}>
            {t('progress.plans_ref')}
          </button>
        )}

        {/* Stats */}
        <div className="stats-row">
          <div className="stat-card">
            <div className="stat-value">{data.streak}</div>
            <div className="stat-label">{t('progress.streak')}</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">{data.word_count}</div>
            <div className="stat-label">{t('progress.words')}</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">{data.due_count}</div>
            <div className="stat-label">{t('vocab.to_review')}</div>
          </div>
        </div>

        {/* XP chart */}
        {data.xp_history.length > 0 && (
          <div className="chart-card">
            <div className="chart-title">{t('progress.xp_week')}</div>
            <div className="chart-bars">
              {data.xp_history.slice(-7).map((h) => (
                <div key={h.date} className="chart-bar-wrap">
                  {h.xp > 0 && <div className="chart-bar-xp">+{h.xp}</div>}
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
            <div className="weak-title">{t('progress.weak')}</div>
            <div className="weak-tags">
              {data.weak_topics.map((t) => (
                <span key={t} className="weak-tag">{t}</span>
              ))}
            </div>
          </div>
        )}
      </div>

    </>
  )
}
