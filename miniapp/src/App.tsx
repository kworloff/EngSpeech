import { Routes, Route, NavLink } from 'react-router-dom'
import VocabPage from './pages/VocabPage'
import ProgressPage from './pages/ProgressPage'
import './App.css'

function App() {
  return (
    <div className="app">
      <Routes>
        <Route path="/" element={<VocabPage />} />
        <Route path="/progress" element={<ProgressPage />} />
      </Routes>

      <nav className="bottom-nav">
        <NavLink to="/" end className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          <span className="nav-icon">📚</span>
          <span>Словарь</span>
        </NavLink>
        <NavLink to="/progress" className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
          <span className="nav-icon">📈</span>
          <span>Прогресс</span>
        </NavLink>
      </nav>
    </div>
  )
}

export default App
