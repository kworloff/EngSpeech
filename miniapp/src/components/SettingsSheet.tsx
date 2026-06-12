import { useEffect, useRef, useState } from 'react'
import { getSettings, patchSettings } from '../api/progress'
import type { Settings } from '../api/progress'
import { useLang } from '../i18n/LangContext'

const PLAN_LABELS: Record<string, string> = {
  free: 'Free', basic: 'Basic', pro: 'Pro', premium: 'Premium',
}

const LANGS: { code: string; flag: string; label: string }[] = [
  { code: 'ru', flag: '🇷🇺', label: 'Русский' },
  { code: 'uk', flag: '🇺🇦', label: 'Українська' },
  { code: 'be', flag: '🇧🇾', label: 'Беларуская' },
  { code: 'kk', flag: '🇰🇿', label: 'Қазақша' },
  { code: 'ro', flag: '🇲🇩', label: 'Română' },
  { code: 'uz', flag: '🇺🇿', label: "O'zbek" },
]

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
  const [notify, setNotify] = useState(true)
  const [nativeLang, setNativeLang] = useState('ru')
  const { setLang, t } = useLang()
  const [topicSaved, setTopicSaved] = useState(false)
  const [saving, setSaving] = useState(false)
  const backdropRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (open && !data) {
      getSettings().then((s) => {
        setData(s)
        setTopic(s.checkin_topic ?? '')
        setNotify(s.notifications_enabled)
        setNativeLang(s.native_lang ?? 'ru')
      })
    }
  }, [open])

  async function saveTopic() {
    setSaving(true)
    await patchSettings({ checkin_topic: topic.trim() || null })
    setSaving(false)
    setTopicSaved(true)
    setTimeout(() => setTopicSaved(false), 2000)
  }

  async function toggleNotify() {
    const next = !notify
    setNotify(next)
    await patchSettings({ notifications_enabled: next })
  }

  async function selectLang(code: string) {
    setNativeLang(code)
    setLang(code)  // немедленно меняем UI
    await patchSettings({ native_lang: code })
  }

  if (!open) return null

  return (
    <div
      className="sheet-backdrop"
      ref={backdropRef}
      onClick={(e) => { if (e.target === backdropRef.current) onClose() }}
    >
      <div className="sheet">
        <div className="sheet-handle" />
        <div className="sheet-header">
          <span className="sheet-title">{t('settings.title')}</span>
          <button className="sheet-close" onClick={onClose}>✕</button>
        </div>

        {!data ? (
          <div className="sheet-loading">{t('loading')}</div>
        ) : (
          <div className="sheet-body">

            {/* Profile */}
            <div className="settings-section">
              <div className="settings-label">{t('settings.profile')}</div>
              <div className="settings-rows">
                <div className="settings-row">
                  <span className="sr-key">{t('settings.name')}</span>
                  <span className="sr-val">{data.first_name}</span>
                </div>
                <div className="settings-row">
                  <span className="sr-key">{t('settings.level')}</span>
                  <span className="sr-val">{data.level} · {LEVEL_LABELS[data.level] ?? data.level}</span>
                </div>
                <div className="settings-row">
                  <span className="sr-key">{t('settings.plan')}</span>
                  <span className="sr-val sr-accent">{PLAN_LABELS[data.subscription] ?? data.subscription}</span>
                </div>
                <div className="settings-row no-border">
                  <span className="sr-key">{t('settings.since')}</span>
                  <span className="sr-val">{data.created_at}</span>
                </div>
              </div>
            </div>

            {/* Notifications */}
            <div className="settings-section">
              <div className="settings-label">{t('settings.notify')}</div>
              <div className="settings-rows">
                <div className="settings-row no-border">
                  <div>
                    <div className="sr-val">{t('settings.notify')}</div>
                    <div className="sr-key" style={{ marginTop: 2 }}>{t('settings.notify_sub')}</div>
                  </div>
                  <button
                    className={`toggle ${notify ? 'on' : ''}`}
                    onClick={toggleNotify}
                    aria-label={t('settings.notify')}
                  >
                    <span className="toggle-thumb" />
                  </button>
                </div>
              </div>
            </div>

            {/* Language */}
            <div className="settings-section">
              <div className="settings-label">{t('settings.lang')}</div>
              <div className="settings-hint">{t('settings.lang_hint')}</div>
              <div className="lang-grid">
                {LANGS.map((l) => (
                  <button
                    key={l.code}
                    className={`lang-btn ${nativeLang === l.code ? 'active' : ''}`}
                    onClick={() => selectLang(l.code)}
                  >
                    <span className="lang-flag">{l.flag}</span>
                    <span className="lang-label">{l.label}</span>
                    {nativeLang === l.code && <span className="lang-check">✓</span>}
                  </button>
                ))}
              </div>
            </div>

            {/* Checkin topic */}
            <div className="settings-section">
              <div className="settings-label">{t('settings.checkin')}</div>
              <div className="settings-hint">{t('settings.checkin_hint')}</div>
              <input
                className="settings-input"
                placeholder="General English"
                value={topic}
                maxLength={100}
                onChange={(e) => setTopic(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && saveTopic()}
              />
              <button className="settings-save" onClick={saveTopic} disabled={saving}>
                {topicSaved ? t('settings.saved') : saving ? '…' : t('settings.save')}
              </button>
            </div>

            {/* Support */}
            <div className="settings-section">
              <div className="settings-label">{t('settings.support')}</div>
              <div className="settings-rows">
                <div className="settings-row">
                  <span className="sr-key">{t('settings.bot')}</span>
                  <span className="sr-val">@engspeech_bot</span>
                </div>
                <div className="settings-row no-border">
                  <span className="sr-key">{t('settings.support')}</span>
                  <span className="sr-val">@EngSpeech_support_bot</span>
                </div>
              </div>
            </div>

          </div>
        )}
      </div>
    </div>
  )
}
