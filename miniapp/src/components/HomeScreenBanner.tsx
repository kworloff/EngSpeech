import { useEffect, useState } from 'react'
import { addToHomeScreen, checkHomeScreenStatus, onTgEvent } from '../tg'

const DISMISS_KEY = 'hs-banner-dismissed'

export default function HomeScreenBanner() {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    if (localStorage.getItem(DISMISS_KEY)) return
    checkHomeScreenStatus((status) => {
      if (status === 'missed' || status === 'unknown') setVisible(true)
    })
    return onTgEvent('homeScreenAdded', () => setVisible(false))
  }, [])

  if (!visible) return null

  function dismiss() {
    localStorage.setItem(DISMISS_KEY, '1')
    setVisible(false)
  }

  return (
    <div className="hs-banner">
      <span className="hs-text">Добавь EngSpeech на главный экран — открывай в один тап</span>
      <button className="hs-add" onClick={addToHomeScreen}>Добавить</button>
      <button className="hs-close" onClick={dismiss} aria-label="Закрыть">✕</button>
    </div>
  )
}
