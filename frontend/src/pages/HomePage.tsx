import { useQuery } from '@tanstack/react-query'
import { getHealth } from '../api/client'

export default function HomePage() {
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth })

  return (
    <main className="page">
      <h1 data-testid="app-title">Bible Story &amp; Worksheet Generator</h1>
      <p className="subtitle">
        Stories, questions and printable worksheets for children, based on verified scripture.
      </p>

      <section className="card" data-testid="health-card">
        <h2>System status</h2>
        {health.isPending && <p data-testid="health-loading">Checking backend…</p>}
        {health.isError && (
          <p className="error" data-testid="health-error">
            Backend unreachable. Is the Django server running on port 8000?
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
    </main>
  )
}
