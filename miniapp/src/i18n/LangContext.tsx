import { createContext, useContext, useState } from 'react'
import type { ReactNode } from 'react'
import { tStr, TG_LANG_MAP, SUPPORTED_LANGS } from './strings'
import type { StrKey } from './strings'

const LS_KEY = 'engspeech_lang'

function detectInitialLang(): string {
  try {
    const saved = localStorage.getItem(LS_KEY)
    if (saved && SUPPORTED_LANGS.includes(saved)) return saved
  } catch { /* private mode */ }
  const tgLang: string = (window as any).Telegram?.WebApp?.initDataUnsafe?.user?.language_code ?? ''
  return TG_LANG_MAP[tgLang.slice(0, 2)] ?? 'ru'
}

interface LangContextValue {
  lang: string
  setLang: (l: string) => void
  t: (key: StrKey) => string
}

const LangContext = createContext<LangContextValue>({
  lang: 'ru',
  setLang: () => {},
  t: (key) => key,
})

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<string>(detectInitialLang)

  function setLang(l: string) {
    if (!SUPPORTED_LANGS.includes(l)) return
    setLangState(l)
    try { localStorage.setItem(LS_KEY, l) } catch { /* private mode */ }
  }

  function t(key: StrKey): string {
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
