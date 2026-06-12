import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { tgReady, tgExpand } from './tg'
import { LangProvider } from './i18n/LangContext'
import App from './App.tsx'
import './index.css'

tgReady()
tgExpand()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <LangProvider>
        <App />
      </LangProvider>
    </BrowserRouter>
  </StrictMode>,
)
