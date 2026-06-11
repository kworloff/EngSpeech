import { Routes, Route, NavLink, useLocation } from 'react-router-dom'
import VocabPage from './pages/VocabPage'
import ProgressPage from './pages/ProgressPage'
import DailyPage from './pages/DailyPage'
import CoursesPage from './pages/CoursesPage'
import ChatPage from './pages/ChatPage'
import ToolsPage from './pages/ToolsPage'
import Logo from './components/Logo'
import HomeScreenBanner from './components/HomeScreenBanner'
import './App.css'

const CardsIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="6" width="13" height="15" rx="2.5" />
    <path d="M8 3.5h10.5A2.5 2.5 0 0 1 21 6v12" />
  </svg>
)

const DailyIcon = (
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

const ToolsIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
  </svg>
)

const ChartIcon = (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
    <path d="M4 20V10" />
    <path d="M10 20V4" />
    <path d="M16 20v-7" />
    <path d="M22 20H2" />
  </svg>
)

function AppInner() {
  const location = useLocation()
  const isChat = location.pathname === '/chat'

  return (
    <div className="app">
      {!isChat && (
        <header className="topbar">
          <Logo size={30} />
          <span className="topbar-title">
            <b>Eng</b>Speech
          </span>
        </header>
      )}

      {!isChat && <HomeScreenBanner />}

      <Routes>
        <Route path="/" element={<VocabPage />} />
        <Route path="/daily" element={<DailyPage />} />
        <Route path="/courses" element={<CoursesPage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/tools" element={<ToolsPage />} />
        <Route path="/progress" element={<ProgressPage />} />
      </Routes>

      <nav className="bottom-nav">
        <NavLink to="/" end className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {CardsIcon}
          <span>Словарь</span>
        </NavLink>
        <NavLink to="/daily" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {DailyIcon}
          <span>Сегодня</span>
        </NavLink>
        <NavLink to="/courses" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {CoursesIcon}
          <span>Курсы</span>
        </NavLink>
        <NavLink to="/chat" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {ChatIcon}
          <span>Чат</span>
        </NavLink>
        <NavLink to="/tools" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {ToolsIcon}
          <span>Инструменты</span>
        </NavLink>
        <NavLink to="/progress" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          {ChartIcon}
          <span>Прогресс</span>
        </NavLink>
      </nav>
    </div>
  )
}

export default function App() {
  return <AppInner />
}
