import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { getCuratedStories, getHealth, listStories, listWorksheets } from '../api/endpoints'
import { useAuth } from '../auth/AuthContext'
import { EmptyState, ErrorMessage, Spinner } from '../components/ui'
import { formatDate, worksheetTypeLabel } from '../lib/labels'

function SystemStatus() {
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth, retry: false })
  return (
    <section className="card status" data-testid="health-card">
      <h2>System status</h2>
      {health.isPending && <p data-testid="health-loading">Checking backend…</p>}
      {health.isError && (
        <p className="error" data-testid="health-error">
          Backend unreachable. Is the Django server running on port 8001?
        </p>
      )}
      {health.data && (
        <dl>
          <dt>API</dt>
          <dd data-testid="health-status">{health.data.status}</dd>
          <dt>Database</dt>
          <dd data-testid="health-database">{health.data.database}</dd>
          <dt>Default translation</dt>
          <dd data-testid="health-translation">{health.data.default_translation}</dd>
          <dt>AI provider</dt>
          <dd data-testid="health-ai-provider">{health.data.ai_provider}</dd>
        </dl>
      )}
    </section>
  )
}

function Welcome() {
  return (
    <>
      <section className="hero" data-testid="hero">
        <h1 data-testid="app-title">Bible Story &amp; Worksheet Generator</h1>
        <p className="subtitle">
          Stories, questions and printable worksheets for children, based on verified scripture.
        </p>
        <div className="actions">
          <Link to="/register" className="btn btn-primary btn-large" data-testid="hero-register">
            Get started
          </Link>
          <Link to="/login" className="btn btn-ghost btn-large" data-testid="hero-login">
            Log in
          </Link>
        </div>
      </section>
      <section className="features">
        <div className="card">
          <h3>1. Pick a passage</h3>
          <p className="muted">
            Choose a well-known story or type any reference, then an age group.
          </p>
        </div>
        <div className="card">
          <h3>2. Get a story</h3>
          <p className="muted">
            An age-appropriate retelling with questions, a memory verse and a lesson plan.
          </p>
        </div>
        <div className="card">
          <h3>3. Print worksheets</h3>
          <p className="muted">Eight worksheet types, with answer keys, in Letter or A4.</p>
        </div>
      </section>
      <SystemStatus />
    </>
  )
}

function Dashboard({ name }: { name: string }) {
  const stories = useQuery({
    queryKey: ['stories', { recent: true }],
    queryFn: () => listStories(),
  })
  const worksheets = useQuery({
    queryKey: ['worksheets', { recent: true }],
    queryFn: () => listWorksheets(),
  })
  const curated = useQuery({
    queryKey: ['curated-stories'],
    queryFn: getCuratedStories,
    staleTime: Infinity,
  })

  return (
    <div data-testid="dashboard">
      <div className="page-header">
        <div>
          <h1 data-testid="app-title">Welcome, {name}</h1>
          <p className="subtitle">What would you like to make today?</p>
        </div>
        <Link
          to="/stories/new"
          className="btn btn-primary btn-large"
          data-testid="dashboard-new-story"
        >
          New story
        </Link>
      </div>

      <div className="stats">
        <Link to="/stories" className="card stat" data-testid="stat-stories">
          <span className="stat-number">{stories.data?.count ?? '–'}</span>
          <span className="muted">stories</span>
        </Link>
        <Link to="/worksheets" className="card stat" data-testid="stat-worksheets">
          <span className="stat-number">{worksheets.data?.count ?? '–'}</span>
          <span className="muted">worksheets</span>
        </Link>
      </div>

      <div className="columns">
        <section className="card" data-testid="recent-stories">
          <div className="section-header">
            <h2>Recent stories</h2>
            <Link to="/stories" className="small">
              All stories
            </Link>
          </div>
          {stories.isPending && <Spinner />}
          <ErrorMessage error={stories.error} />
          {stories.data?.count === 0 && (
            <EmptyState title="No stories yet." testId="recent-stories-empty">
              <Link to="/stories/new">Make your first story</Link>
            </EmptyState>
          )}
          <ul className="list">
            {stories.data?.results.slice(0, 5).map((s) => (
              <li key={s.id} className="list-item" data-testid="recent-story">
                <Link to={`/stories/${s.id}`} className="list-title">
                  {s.title}
                </Link>
                <span className="muted small">
                  {s.bible_reference} · ages {s.age_group} · {formatDate(s.created_at)}
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section className="card" data-testid="recent-worksheets">
          <div className="section-header">
            <h2>Recent worksheets</h2>
            <Link to="/worksheets" className="small">
              All worksheets
            </Link>
          </div>
          {worksheets.isPending && <Spinner />}
          {worksheets.data?.count === 0 && (
            <p className="muted">None yet. Open a story to make one.</p>
          )}
          <ul className="list">
            {worksheets.data?.results.slice(0, 5).map((w) => (
              <li key={w.id} className="list-item" data-testid="recent-worksheet">
                <Link to={`/worksheets/${w.id}`} className="list-title">
                  {w.title}
                </Link>
                <span className="muted small">{worksheetTypeLabel(w.worksheet_type)}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card" data-testid="quick-start">
        <h2>Quick start</h2>
        <div className="chips">
          {curated.data?.slice(0, 8).map((s) => (
            <Link
              key={s.reference}
              to={`/stories/new?reference=${encodeURIComponent(s.reference)}`}
              className="chip"
              data-testid="quick-start-story"
            >
              {s.title}
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}

export default function HomePage() {
  const { user } = useAuth()
  return user ? <Dashboard name={user.first_name || user.email} /> : <Welcome />
}
