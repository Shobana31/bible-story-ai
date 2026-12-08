import { Link } from 'react-router-dom'

const EXAMPLES = [
  'Why did Daniel pray three times a day?',
  'What can children learn from David?',
  'Explain Noah to a 5-year-old.',
  'Give me five questions about Joseph.',
]

/** The Bible learning assistant arrives in Phase 7; the page shows what it will do. */
export function AssistantPage() {
  return (
    <section data-testid="assistant-page">
      <h1>Bible learning assistant</h1>
      <div className="alert alert-info" data-testid="assistant-coming-soon">
        <p>
          <strong>Coming soon.</strong> The assistant will answer children's Bible questions with
          references from the Bible database, and politely decline questions that aren't about Bible
          learning.
        </p>
      </div>
      <section className="card chat" aria-disabled="true">
        <h2>Try asking</h2>
        <ul className="chips">
          {EXAMPLES.map((q) => (
            <li key={q} className="chip chip-disabled" data-testid="assistant-example">
              {q}
            </li>
          ))}
        </ul>
        <form className="chat-input" onSubmit={(e) => e.preventDefault()}>
          <input
            disabled
            placeholder="Ask a question about a Bible story…"
            aria-label="Question"
            data-testid="assistant-input"
          />
          <button type="submit" className="btn btn-primary" disabled data-testid="assistant-send">
            Ask
          </button>
        </form>
      </section>
    </section>
  )
}

export function NotFoundPage() {
  return (
    <section className="empty" data-testid="not-found">
      <h1>Page not found</h1>
      <p className="muted">That page doesn't exist.</p>
      <Link to="/" className="btn btn-primary">
        Go home
      </Link>
    </section>
  )
}
