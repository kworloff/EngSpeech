import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { tStr } from './strings'

interface LangContextValue {
  lang: string
  setLang: (l: string) => void
  t: (key: string) => string
}

const LangContext = createContext<LangContextValue>({
  lang: 'ru',
  setLang: () => {},
  t: (key) => key,
})

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<string>('ru')

  useEffect(() => {
    // Try to get language from Telegram WebApp user data first
    const tgLang = (window as any).Telegram?.WebApp?.initDataUnsafe?.user?.language_code ?? ''
    const mapped: Record<string, string> = { uk: 'uk', be: 'be', kk: 'kk', ro: 'ro', uz: 'uz' }
    const initial = mapped[tgLang?.slice(0, 2)] ?? 'ru'
    setLangState(initial)
  }, [])

  function setLang(l: string) {
    setLangState(l)
  }

  function t(key: string): string {
    return tStr(lang, key)
  }

  return (
    <LangContext.Provider value={{ lang, setLang, t }}>
      {children}
    </LangContext.Provider>
  )
}

export function useLang() {
  return useContext(LangContext)
}
