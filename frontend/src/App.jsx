import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { useApp } from './store'
import Welcome from './pages/Welcome'
import Overview from './pages/Overview'
import Evidence from './pages/Evidence'
import GitHub from './pages/GitHub'
import Verification from './pages/Verification'
import Assessment from './pages/Assessment'
import Passport from './pages/Passport'
import Employers from './pages/Employers'
import Reviews from './pages/Reviews'
import Settings from './pages/Settings'
const pages = [
  ['/', 'Overview', Overview],
  ['/evidence', 'Evidence Vault', Evidence],
  ['/github', 'GitHub Intelligence', GitHub],
  ['/verification', 'Verification Centre', Verification],
  ['/assessment', 'Skill Assessment', Assessment],
  ['/passport', 'Skill Passport', Passport],
  ['/employers', 'Employer Portal', Employers],
  ['/reviews', 'Review Queue', Reviews],
  ['/privacy', 'Privacy & Settings', Settings],
]
export default function App() {
  const { user, error, busy } = useApp()
  if (!user) return <Welcome />
  return <div className="shell">
    <nav aria-label="Main"><strong className="brand">Yantrajna<small>Proof of Work</small></strong>
      {pages.map(([to, label]) => <NavLink key={to} to={to} end>{label}</NavLink>)}</nav>
    <main>
      {busy && <p className="notice" role="status">{busy === 'analyze' ? 'Analysing your evidence. This can take a moment.' : 'Scoring your answers…'}</p>}
      {error && <p className="notice bad" role="alert">{error}</p>}
      <Routes>{pages.map(([to, , C]) => <Route key={to} path={to} element={<C />} />)}<Route path="*" element={<Navigate to="/" />} /></Routes>
    </main></div>
}
