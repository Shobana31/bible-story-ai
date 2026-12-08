import { useEffect, useState, type ReactNode } from 'react'
import { ApiError } from '../api/client'
import type { Scripture } from '../api/types'

/** A friendly error box. For AI failures it links the audit record id. */
export function ErrorMessage({
  error,
  testId = 'error-message',
}: {
  error: unknown
  testId?: string
}) {
  if (!error) return null
  const message = error instanceof Error ? error.message : String(error)
  const aiRequestId = error instanceof ApiError ? error.aiRequestId : undefined
  return (
    <div className="alert alert-error" role="alert" data-testid={testId}>
      <p>{message}</p>
      {aiRequestId !== undefined && (
        <p className="muted small" data-testid={`${testId}-ai-request`}>
          Nothing was saved. AI request #{aiRequestId} has the details.
        </p>
      )}
    </div>
  )
}

export function Spinner({
  label = 'Loading…',
  testId = 'loading',
}: {
  label?: string
  testId?: string
}) {
  return (
    <p className="loading" role="status" data-testid={testId}>
      <span className="spinner" aria-hidden="true" /> {label}
    </p>
  )
}

/**
 * Shown while the AI works. Local models can take a minute or more, so the
 * panel counts the seconds and says what is happening.
 */
export function GeneratingPanel({
  what,
  testId = 'generating',
}: {
  what: string
  testId?: string
}) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [])
  return (
    <div className="generating" role="status" aria-live="polite" data-testid={testId}>
      <span className="spinner spinner-large" aria-hidden="true" />
      <div>
        <p className="generating-title">Writing your {what}…</p>
        <p className="muted small">
          <span data-testid={`${testId}-seconds`}>{seconds}</span> s. With a local model this can
          take a minute or two. Please keep this page open.
        </p>
      </div>
    </div>
  )
}

/** Scripture from the Bible database, always kept visually apart from AI-written text. */
export function ScriptureBlock({
  scripture,
  testId = 'scripture',
}: {
  scripture: Scripture
  testId?: string
}) {
  return (
    <section className="scripture" aria-label="Scripture" data-testid={testId}>
      <header className="scripture-header">
        <span className="badge badge-scripture">Scripture</span>
        <h3 data-testid={`${testId}-reference`}>
          {scripture.reference} <span className="muted">({scripture.translation})</span>
        </h3>
      </header>
      {scripture.fell_back && (
        <p className="alert alert-info small" data-testid={`${testId}-fallback`}>
          {scripture.note ||
            `${scripture.requested_translation} isn't available for this passage, so ${scripture.translation} is shown.`}
        </p>
      )}
      <div className="scripture-text" data-testid={`${testId}-text`}>
        {scripture.verses.map((v, i) => {
          const showChapter = v.chapter !== scripture.verses[i - 1]?.chapter
          return (
            <span key={`${v.chapter}:${v.verse}`}>
              <sup className="verse-number">
                {showChapter ? `${v.chapter}:` : ''}
                {v.verse}
              </sup>
              {v.text}{' '}
            </span>
          )
        })}
      </div>
      {scripture.copyright_notice && (
        <p className="copyright" data-testid={`${testId}-copyright`}>
          {scripture.copyright_notice}
        </p>
      )}
    </section>
  )
}

export function MemoryVerse({
  reference,
  text,
  notice,
}: {
  reference: string
  text: string
  notice?: string
}) {
  return (
    <section
      className="scripture scripture-memory"
      aria-label="Memory verse"
      data-testid="memory-verse"
    >
      <header className="scripture-header">
        <span className="badge badge-scripture">Memory verse</span>
        <h3 data-testid="memory-verse-reference">{reference}</h3>
      </header>
      <blockquote className="scripture-text" data-testid="memory-verse-text">
        {text}
      </blockquote>
      {notice && <p className="copyright">{notice}</p>}
    </section>
  )
}

export function EmptyState({
  title,
  children,
  testId,
}: {
  title: string
  children?: ReactNode
  testId: string
}) {
  return (
    <div className="empty" data-testid={testId}>
      <p className="empty-title">{title}</p>
      {children}
    </div>
  )
}
