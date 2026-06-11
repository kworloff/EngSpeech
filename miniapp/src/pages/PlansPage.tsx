import { useEffect, useState } from 'react'
import { createInvoice, getPlans, getReferral } from '../api/payments'
import type { Plan, PlansInfo, Referral } from '../api/payments'
import { copyToClipboard, openInvoice, openTelegramLink } from '../tg'

const PLAN_LABELS: Record<string, string> = {
  free: 'Бесплатный', basic: 'Basic', pro: 'Pro', pro_year: 'Pro (год)', premium: 'Premium',
}

const DUOLINGO_NOTE = 'Duolingo Super — 750 ₽/мес'

export default function PlansPage({ onBack }: { onBack: () => void }) {
  const [info, setInfo] = useState<PlansInfo | null>(null)
  const [referral, setReferral] = useState<Referral | null>(null)
  const [buying, setBuying] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  useEffect(() => {
    getPlans().then(setInfo)
    getReferral().then(setReferral)
  }, [])

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 2500)
  }

  async function handleBuy(plan: Plan) {
    setBuying(plan.key)
    try {
      const { url } = await createInvoice(plan.key)
      openInvoice(url, (status) => {
        setBuying(null)
        if (status === 'paid') {
          showToast('✓ Оплата прошла! Подписка активирована.')
          getPlans().then(setInfo)
        } else if (status === 'cancelled') {
          // silent
        } else if (status === 'failed') {
          showToast('Ошибка оплаты. Попробуй ещё раз.')
        }
      })
    } catch {
      showToast('Не удалось создать счёт. Попробуй позже.')
      setBuying(null)
    }
  }

  function handleCopyLink() {
    if (!referral) return
    copyToClipboard(referral.link)
    showToast('Ссылка скопирована!')
  }

  function handleShareLink() {
    if (!referral) return
    const text = encodeURIComponent(
      `Учу английский в EngSpeech — AI-диалог, голосовая практика, разбор ошибок. Попробуй бесплатно: ${referral.link}`
    )
    openTelegramLink(`https://t.me/share/url?url=${encodeURIComponent(referral.link)}&text=${text}`)
  }

  if (!info) return <div className="page-center">Загрузка...</div>

  return (
    <div className="plans-page">
      {toast && <div className="plans-toast">{toast}</div>}

      <button className="back-btn-top" onClick={onBack}>← Назад</button>

      {/* Current plan */}
      <div className="plans-current">
        <span className="plans-current-label">Твой план</span>
        <span className="plans-current-value">{PLAN_LABELS[info.current_plan] ?? info.current_plan}</span>
        {info.subscription_until && (
          <span className="plans-current-until">до {info.subscription_until}</span>
        )}
      </div>

      {/* Plans */}
      <div className="plans-list">
        {info.plans.map((plan) => (
          <PlanCard
            key={plan.key}
            plan={plan}
            isCurrent={plan.is_current || info.current_plan === plan.key}
            buying={buying === plan.key}
            onBuy={() => handleBuy(plan)}
          />
        ))}
      </div>

      {/* Duolingo comparison */}
      <div className="plans-compare">
        <div className="plans-compare-title">Почему EngSpeech?</div>
        <div className="plans-compare-row"><span>✅ Живой AI-диалог</span><span className="compare-no">❌ Duolingo</span></div>
        <div className="plans-compare-row"><span>✅ Голосовая практика</span><span className="compare-no">❌ Duolingo</span></div>
        <div className="plans-compare-row"><span>✅ Разбор ошибок AI</span><span className="compare-no">❌ Duolingo</span></div>
        <div className="plans-compare-row"><span>✅ Pro — 250 ₽/мес</span><span className="compare-no">{DUOLINGO_NOTE}</span></div>
      </div>

      {/* Referral */}
      {referral && (
        <div className="referral-card">
          <div className="referral-title">Пригласи друга — получи бонус</div>
          <div className="referral-desc">
            За каждого друга, купившего подписку, ты получаешь <b>+{referral.reward_days} дней</b> к своему плану.
          </div>

          <div className="referral-stats">
            <div className="ref-stat">
              <div className="ref-stat-val">{referral.total}</div>
              <div className="ref-stat-label">приглашено</div>
            </div>
            <div className="ref-stat">
              <div className="ref-stat-val">{referral.active}</div>
              <div className="ref-stat-label">активных</div>
            </div>
            <div className="ref-stat">
              <div className="ref-stat-val">{referral.active * referral.reward_days}</div>
              <div className="ref-stat-label">дней получено</div>
            </div>
          </div>

          <div className="referral-link">{referral.link}</div>

          <div className="referral-actions">
            <button className="ref-btn" onClick={handleCopyLink}>Скопировать</button>
            <button className="ref-btn primary" onClick={handleShareLink}>Поделиться</button>
          </div>
        </div>
      )}
    </div>
  )
}

function PlanCard({
  plan, isCurrent, buying, onBuy,
}: {
  plan: Plan
  isCurrent: boolean
  buying: boolean
  onBuy: () => void
}) {
  const isPopular = plan.key === 'pro'
  const isYearly = plan.key === 'pro_year'

  return (
    <div className={`plan-card ${isCurrent ? 'current' : ''} ${isPopular ? 'popular' : ''}`}>
      {isPopular && !isCurrent && <div className="plan-popular-badge">Популярный</div>}
      {isYearly && <div className="plan-popular-badge save">–33%</div>}

      <div className="plan-card-top">
        <div className="plan-name">
          <span className="plan-emoji">{plan.emoji}</span>
          <span className="plan-label">{plan.label}</span>
        </div>
        <div className="plan-price">
          <span className="plan-stars">{plan.stars} ★</span>
          <span className="plan-rub">{plan.price_rub} ₽</span>
        </div>
      </div>

      <div className="plan-desc">{plan.description}</div>

      {isCurrent ? (
        <div className="plan-current-tag">Текущий план</div>
      ) : (
        <button
          className={`plan-buy-btn ${isPopular || isYearly ? 'primary' : ''}`}
          onClick={onBuy}
          disabled={buying}
        >
          {buying ? '...' : `Купить за ${plan.stars} ★`}
        </button>
      )}
    </div>
  )
}
