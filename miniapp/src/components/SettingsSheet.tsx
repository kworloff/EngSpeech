import { useEffect, useRef, useState } from 'react'
import { getSettings, patchSettings } from '../api/progress'
import type { Settings } from '../api/progress'

const PLAN_LABELS: Record<string, string> = {
  free: 'Free',
  basic: 'Basic',
  pro: 'Pro',
  premium: 'Premium',
}

const LEVEL_LABELS: Record<string, string> = {
  A1: 'Beginner', A2: 'Elementary',
  B1: 'Intermediate', B2: 'Upper-Intermediate',
  C1: 'Advanced', C2: 'Proficient',
}

interface Props {
  open: boolean
  onClose: () => void
}

export default function SettingsSheet({ open, onClose }: Props) {
  const [data, setData] = useState<Settings | null>(null)
  const [topic, setTopic] = useState('')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const backdropRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (open && !data) {
      getSettings().then((s) => {
        setData(s)
        setTopic(s.checkin_topic ?? '')
      })
    }
  }, [open])

  async function saveTopic() {
    if (!data) return
    setSaving(true)
    await patchSettings({ checkin_topic: topic.trim() || null })
    setSaving(false)
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  if (!open) return null

  return (
    <div className="sheet-backdrop" ref={backdropRef} onClick={(e) => { if (e.target === backdropRef.current) onClose() }}>
      <div className="sheet">
        <div className="sheet-handle" />
        <div className="sheet-header">
          <span className="sheet-title">Настройки</span>
          <button className="sheet-close" onClick={onClose}>✕</button>
        </div>

        {!data ? (
          <div className="sheet-loading">Загрузка...</div>
        ) : (
          <div className="sheet-body">
            {/* Profile info */}
            <div className="settings-section">
              <div className="settings-label">Профиль</div>
              <div className="settings-row">
                <span className="sr-key">Имя</span>
                <span className="sr-val">{data.first_name}</span>
              </div>
              <div className="settings-row">
                <span className="sr-key">Уровень</span>
                <span className="sr-val">{data.level} · {LEVEL_LABELS[data.level] ?? data.level}</span>
              </div>
              <div className="settings-row">
                <span className="sr-key">Тариф</span>
                <span className="sr-val sr-accent">{PLAN_LABELS[data.subscription] ?? data.subscription}</span>
              </div>
              <div className="settings-row">
                <span className="sr-key">В приложении с</span>
                <span className="sr-val">{data.created_at}</span>
              </div>
            </div>

            {/* Checkin topic */}
            <div className="settings-section">
              <div className="settings-label">Тема чек-ина</div>
              <div className="settings-hint">Вопросы будут на эту тему. Например: «Work meetings», «Travel», «Technology».</div>
              <input
                className="settings-input"
                placeholder="General English"
                value={topic}
                maxLength={100}
                onChange={(e) => setTopic(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && saveTopic()}
              />
              <button className="settings-save" onClick={saveTopic} disabled={saving}>
                {saved ? '✓ Сохранено' : saving ? '…' : 'Сохранить'}
              </button>
            </div>

            {/* App info */}
            <div className="settings-section">
              <div className="settings-label">Приложение</div>
              <div className="settings-row">
                <span className="sr-key">Бот</span>
                <span className="sr-val">@engspeech_bot</span>
              </div>
              <div className="settings-row">
                <span className="sr-key">Поддержка</span>
                <span className="sr-val">@EngSpeech_support_bot</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
