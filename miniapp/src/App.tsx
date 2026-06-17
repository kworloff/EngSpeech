import { useEffect, useState } from 'react'
import { Routes, Route, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useLang } from './i18n/LangContext'
import { getSettings } from './api/progress'
import { startIelts } from './api/chat'
import VocabPage from './pages/VocabPage'
import ProgressPage from './pages/ProgressPage'
import DailyPage from './pages/DailyPage'
import CoursesPage from './pages/CoursesPage'
import ChatPage from './pages/ChatPage'
import ToolsPage from './pages/ToolsPage'
import GamesPage from './pages/GamesPage'
import HomeScreenBanner from './components/HomeScreenBanner'
import SettingsSheet from './components/SettingsSheet'
import './App.css'

const HomeIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="2.5" />
    <path d="M16 2v4M8 2v4M3 10h18" />
    <path d="M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01" />
  </svg>
)

const CoursesIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
    <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
    <path d="M9 7h6M9 11h6M9 15h4" />
  </svg>
)

const ChatIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
  </svg>
)

const MoreIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="3" width="7" height="7" rx="1.5" />
    <rect x="14" y="3" width="7" height="7" rx="1.5" />
    <rect x="3" y="14" width="7" height="7" rx="1.5" />
    <rect x="14" y="14" width="7" height="7" rx="1.5" />
  </svg>
)

// Icons for the More sheet grid
const ToolsGridIcon = (
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
  </svg>
)

const ProgressGridIcon = (
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
    <path d="M4 20V10" />
    <path d="M10 20V4" />
    <path d="M16 20v-7" />
    <path d="M22 20H2" />
  </svg>
)

const VocabGridIcon = (
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
    <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
    <path d="M9 7h6M9 11h6M9 15h4" />
  </svg>
)

const GamesGridIcon = (
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <rect x="2" y="6" width="20" height="12" rx="4" />
    <path d="M6 12h4M8 10v4" />
    <circle cx="15" cy="11" r="1" fill="currentColor" stroke="none" />
    <circle cx="18" cy="13" r="1" fill="currentColor" stroke="none" />
  </svg>
)

const IeltsGridIcon = (
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="8" r="4" />
    <path d="M6 20v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2" />
    <path d="M9 13l1.5 4L12 15l1.5 2L15 13" />
  </svg>
)

const SettingsGridIcon = (
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
  </svg>
)

interface MoreSheetProps {
  open: boolean
  onClose: () => void
  onSettings: () => void
  onIelts: () => void
}

function MoreSheet({ open, onClose, onSettings, onIelts }: MoreSheetProps) {
  const { t } = useLang()
  const navigate = useNavigate()
  const location = useLocation()

  function go(path: string) {
    navigate(path)
    onClose()
  }

  const MORE_PAGES = [
    { path: '/tools',    icon: ToolsGridIcon,    label: t('nav.tools'),    color: '#4C52C4' },
    { path: '/progress', icon: ProgressGridIcon, label: t('nav.progress'), color: '#0ea5e9' },
    { path: '/vocab',    icon: VocabGridIcon,    label: t('nav.vocab'),    color: '#10b981' },
    { path: '/games',    icon: GamesGridIcon,    label: t('nav.games'),    color: '#f59e0b' },
  ]

  return (
    <>
      {open && <div className="more-overlay" onClick={onClose} />}
      <div className={`more-sheet ${open ? 'open' : ''}`}>
        <div className="more-sheet-handle" />
        <div className="more-grid">
          {MORE_PAGES.map(({ path, icon, label, color }) => {
            const active = location.pathname === path
            return (
              <button
                key={path}
                className={`more-grid-item ${active ? 'active' : ''}`}
                onClick={() => go(path)}
              >
                <div className="more-grid-icon" style={{ background: color }}>
                  {icon}
                </div>
                <span className="more-grid-label">{label}</span>
              </button>
            )
          })}
          <button
            className="more-grid-item"
            onClick={() => { onClose(); onIelts() }}
          >
            <div className="more-grid-icon" style={{ background: '#8b5cf6' }}>
              {IeltsGridIcon}
            </div>
            <span className="more-grid-label">IELTS</span>
          </button>
          <button
            className="more-grid-item"
            onClick={() => { onClose(); onSettings() }}
          >
            <div className="more-grid-icon" style={{ background: '#6b7280' }}>
              {SettingsGridIcon}
            </div>
            <span className="more-grid-label">{t('settings.title')}</span>
          </button>
        </div>
      </div>
    </>
  )
}

function AppInner() {
  const location = useLocation()
  const navigate = useNavigate()
  const isChat = location.pathname === '/chat'
  const { t, setLang } = useLang()
  const [moreOpen, setMoreOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)

  async function handleIelts() {
    setMoreOpen(false)
    try {
      await startIelts()
    } catch {}
    navigate('/chat')
  }

  useEffect(() => {
    getSettings().then((s) => { if (s.native_lang) setLang(s.native_lang) }).catch(() => {})
  }, [])

  // Close more sheet on route change
  useEffect(() => {
    setMoreOpen(false)
  }, [location.pathname])

  const moreActive = ['/tools', '/progress', '/vocab', '/games'].includes(location.pathname)

  return (
    <div className="app">
      {!isChat && <HomeScreenBanner />}

      <Routes>
        <Route path="/" element={<DailyPage />} />
        <Route path="/vocab" element={<VocabPage />} />
        <Route path="/courses" element={<CoursesPage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/tools" element={<ToolsPage />} />
        <Route path="/games" element={<GamesPage />} />
        <Route path="/progress" element={<ProgressPage />} />
      </Routes>

      <MoreSheet open={moreOpen} onClose={() => setMoreOpen(false)} onSettings={() => setSettingsOpen(true)} onIelts={handleIelts} />
      <SettingsSheet open={settingsOpen} onClose={() => setSettingsOpen(false)} />

      <nav className="bottom-nav">
        <NavLink to="/" end className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {HomeIcon}
          <span>{t('nav.home')}</span>
        </NavLink>
        <NavLink to="/courses" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {CoursesIcon}
          <span>{t('nav.courses')}</span>
        </NavLink>
        <NavLink to="/chat" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {ChatIcon}
          <span>{t('nav.chat')}</span>
        </NavLink>
        <button
          className={`nav-item ${moreActive || moreOpen ? 'active' : ''}`}
          onClick={() => setMoreOpen((v) => !v)}
        >
          {MoreIcon}
          <span>{t('nav.more')}</span>
        </button>
      </nav>
    </div>
  )
}

export default function App() {
  return <AppInner />
}
