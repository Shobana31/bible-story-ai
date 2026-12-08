import { Link, NavLink, Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { Spinner } from './ui'

const NAV = [
  { to: '/', label: 'Home', end: true, testId: 'nav-home' },
  { to: '/stories/new', label: 'New story', end: true, testId: 'nav-new-story' },
  { to: '/stories', label: 'My stories', end: true, testId: 'nav-stories' },
  { to: '/worksheets', label: 'My worksheets', end: false, testId: 'nav-worksheets' },
  { to: '/assistant', label: 'Assistant', end: true, testId: 'nav-assistant' },
]

export function Layout() {
  const { user, logout } = useAuth()
  return (
    <div className="app">
      <header className="topbar" data-testid="topbar">
        <Link to="/" className="brand" data-testid="brand">
          <span className="brand-mark" aria-hidden="true">
            ✦
          </span>{' '}
          Bible Story AI
        </Link>
        {user && (
          <nav className="nav" aria-label="Main" data-testid="main-nav">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} data-testid={item.testId}>
                {item.label}
              </NavLink>
            ))}
          </nav>
        )}
        <div className="account">
          {user ? (
            <>
              <span className="muted small" data-testid="current-user">
                {user.first_name || user.email}
              </span>
              <button
                type="button"
                className="btn btn-ghost btn-small"
                onClick={logout}
                data-testid="logout-button"
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn btn-ghost btn-small" data-testid="nav-login">
                Log in
              </Link>
              <Link to="/register" className="btn btn-primary btn-small" data-testid="nav-register">
                Sign up
              </Link>
            </>
          )}
        </div>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="footer muted small">
        Scripture comes from the Bible database, never from the AI. Stories are AI-written
        retellings.
      </footer>
    </div>
  )
}

/** Pages that need a signed-in user. Others are sent to the login page and brought back after. */
export function RequireAuth() {
  const { user, checking } = useAuth()
  const location = useLocation()
  if (checking) return <Spinner label="Checking your session…" testId="session-loading" />
  if (!user)
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return <Outlet />
}
