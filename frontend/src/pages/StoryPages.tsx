import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { deleteStory, getAgeGroups, getStory, listStories, listWorksheets } from '../api/endpoints'
import type { Question, Story } from '../api/types'
import { EmptyState, ErrorMessage, MemoryVerse, ScriptureBlock, Spinner } from '../components/ui'
import { formatDate, outputTypeLabel, worksheetTypeLabel } from '../lib/labels'

// --- list -------------------------------------------------------------------------

export function StoriesPage() {
  const [params, setParams] = useSearchParams()
  const search = params.get('search') ?? ''
  const ageGroup = params.get('age_group') ?? ''
  const page = Number(params.get('page') ?? 1)
  const [searchText, setSearchText] = useState(search)

  const ageGroups = useQuery({
    queryKey: ['age-groups'],
    queryFn: getAgeGroups,
    staleTime: Infinity,
  })
  const stories = useQuery({
    queryKey: ['stories', { search, ageGroup, page }],
    queryFn: () => listStories({ search, age_group: ageGroup, page }),
    placeholderData: keepPreviousData,
  })

  function update(next: Record<string, string>) {
    const merged = { search, age_group: ageGroup, ...next }
    setParams(Object.fromEntries(Object.entries(merged).filter(([, v]) => v)))
  }

  return (
    <section data-testid="stories-page">
      <div className="page-header">
        <h1>My stories</h1>
        <Link to="/stories/new" className="btn btn-primary" data-testid="new-story-link">
          New story
        </Link>
      </div>
      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault()
          update({ search: searchText.trim(), page: '' })
        }}
      >
        <input
          type="search"
          placeholder="Search title or passage"
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          aria-label="Search stories"
          data-testid="stories-search"
        />
        <select
          value={ageGroup}
          onChange={(e) => update({ age_group: e.target.value, page: '' })}
          aria-label="Age group"
          data-testid="stories-age-filter"
        >
          <option value="">All ages</option>
          {ageGroups.data?.map((g) => (
            <option key={g.code} value={g.code}>
              Ages {g.code}
            </option>
          ))}
        </select>
        <button type="submit" className="btn btn-ghost" data-testid="stories-search-button">
          Search
        </button>
      </form>

      {stories.isPending && <Spinner label="Loading stories…" />}
      <ErrorMessage error={stories.error} />
      {stories.data && stories.data.count === 0 && (
        <EmptyState
          title={search || ageGroup ? 'No stories match.' : 'No stories yet.'}
          testId="stories-empty"
        >
          <Link to="/stories/new" className="btn btn-primary">
            Make your first story
          </Link>
        </EmptyState>
      )}
      <ul className="list" data-testid="stories-list">
        {stories.data?.results.map((s) => (
          <li key={s.id} className="list-item" data-testid="story-row" data-story-id={s.id}>
            <Link to={`/stories/${s.id}`} className="list-title">
              {s.title}
            </Link>
            <span className="muted small">
              {s.bible_reference} · {s.translation} · ages {s.age_group} ·{' '}
              {outputTypeLabel(s.output_type)} · {formatDate(s.created_at)}
            </span>
          </li>
        ))}
      </ul>
      {stories.data && (stories.data.next || stories.data.previous) && (
        <div className="pager" data-testid="stories-pager">
          <button
            type="button"
            className="btn btn-ghost btn-small"
            disabled={!stories.data.previous}
            onClick={() => update({ page: String(page - 1) })}
            data-testid="stories-prev"
          >
            Previous
          </button>
          <span className="muted small">Page {page}</span>
          <button
            type="button"
            className="btn btn-ghost btn-small"
            disabled={!stories.data.next}
            onClick={() => update({ page: String(page + 1) })}
            data-testid="stories-next"
          >
            Next
          </button>
        </div>
      )}
    </section>
  )
}

// --- detail -----------------------------------------------------------------------

function QuestionList({
  questions,
  title,
  testId,
}: {
  questions: Question[]
  title: string
  testId: string
}) {
  const [showAnswers, setShowAnswers] = useState(false)
  if (!questions.length) return null
  const answerable = questions.some((q) => q.answer)
  return (
    <section className="card" data-testid={testId}>
      <div className="section-header">
        <h2>{title}</h2>
        {answerable && (
          <button
            type="button"
            className="btn btn-ghost btn-small"
            onClick={() => setShowAnswers((v) => !v)}
            aria-pressed={showAnswers}
            data-testid={`${testId}-toggle-answers`}
          >
            {showAnswers ? 'Hide answers' : 'Show answers'}
          </button>
        )}
      </div>
      <ol className="questions">
        {questions.map((q) => (
          <li key={q.id} data-testid="question" data-question-type={q.question_type}>
            <p>{q.prompt}</p>
            {q.options && q.options.length > 0 && (
              <ol className="options" type="a">
                {q.options.map((o) => (
                  <li key={o} className={showAnswers && o === q.answer ? 'correct' : ''}>
                    {o}
                  </li>
                ))}
              </ol>
            )}
            {q.question_type === 'true_false' && !q.options?.length && (
              <p className="muted small">True or false?</p>
            )}
            {showAnswers && q.answer && (
              <p className="answer" data-testid="question-answer">
                Answer: {q.answer}
              </p>
            )}
          </li>
        ))}
      </ol>
    </section>
  )
}

function StoryBody({ story }: { story: Story }) {
  const discussion = story.questions.filter((q) => q.question_type === 'discussion')
  const comprehension = story.questions.filter((q) => q.question_type !== 'discussion')
  return (
    <>
      {story.scripture && <ScriptureBlock scripture={story.scripture} />}

      <section className="card story-text" data-testid="story-text">
        <span className="badge badge-ai">AI-written retelling</span>
        {story.story_text.split(/\n{2,}/).map((paragraph, i) => (
          <p key={i}>{paragraph}</p>
        ))}
      </section>

      {story.memory_verse_reference && story.memory_verse_text && (
        <MemoryVerse
          reference={story.memory_verse_reference}
          text={story.memory_verse_text}
          notice={story.copyright_notice}
        />
      )}

      {story.moral_lesson && (
        <section className="card" data-testid="moral-lesson">
          <h2>What we learn</h2>
          <p>{story.moral_lesson}</p>
        </section>
      )}

      <QuestionList questions={comprehension} title="Questions" testId="questions" />
      <QuestionList questions={discussion} title="Talk about it" testId="discussion" />

      {story.activities.length > 0 && (
        <section className="card" data-testid="activities">
          <h2>Activities</h2>
          <ul className="activities">
            {story.activities.map((a) => (
              <li key={a.title} data-testid="activity">
                <p>
                  <span className="badge">{a.kind}</span> <strong>{a.title}</strong>{' '}
                  <span className="muted small">· {a.minutes} min</span>
                </p>
                <p>{a.instructions}</p>
                {a.materials.length > 0 && (
                  <p className="muted small">You need: {a.materials.join(', ')}</p>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {story.lesson_plan && (
        <section className="card" data-testid="lesson-plan">
          <h2>Lesson plan</h2>
          <p>
            <strong>Objective:</strong> {story.lesson_plan.objective}
          </p>
          <ol className="lesson-steps">
            {story.lesson_plan.steps.map((step) => (
              <li key={step.title} data-testid="lesson-step">
                <strong>{step.title}</strong>{' '}
                <span className="muted small">({step.minutes} min)</span>
                <p>{step.description}</p>
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  )
}

export function StoryPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const story = useQuery({
    queryKey: ['story', id],
    queryFn: () => getStory(id),
    enabled: Number.isFinite(id),
  })
  const worksheets = useQuery({
    queryKey: ['worksheets', { story: id }],
    queryFn: () => listWorksheets({ story: id }),
  })

  const remove = useMutation({
    mutationFn: () => deleteStory(id),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ['story', id] })
      queryClient.invalidateQueries({ queryKey: ['stories'] })
      queryClient.invalidateQueries({ queryKey: ['worksheets'] })
      navigate('/stories')
    },
  })

  if (story.isPending) return <Spinner label="Loading story…" />
  if (story.error) return <ErrorMessage error={story.error} testId="story-error" />
  const s = story.data

  return (
    <article data-testid="story-page" data-story-id={s.id}>
      <div className="page-header">
        <div>
          <h1 data-testid="story-title">{s.title}</h1>
          <p className="muted" data-testid="story-meta">
            {s.bible_reference} · {s.translation} · ages {s.age_group} · {s.reading_level} ·{' '}
            {outputTypeLabel(s.output_type)}
          </p>
        </div>
        <div className="header-actions">
          <Link
            to={`/worksheets/new?story=${s.id}`}
            className="btn btn-primary"
            data-testid="make-worksheet"
          >
            Make a worksheet
          </Link>
          <button
            type="button"
            className="btn btn-danger-ghost"
            disabled={remove.isPending}
            onClick={() => {
              if (window.confirm('Delete this story and its worksheets?')) remove.mutate()
            }}
            data-testid="delete-story"
          >
            Delete
          </button>
        </div>
      </div>
      <ErrorMessage error={remove.error} />

      <StoryBody story={s} />

      <section className="card" data-testid="story-worksheets">
        <h2>Worksheets for this story</h2>
        {worksheets.data?.count === 0 && <p className="muted">None yet.</p>}
        <ul className="list">
          {worksheets.data?.results.map((w) => (
            <li key={w.id} className="list-item" data-testid="story-worksheet-row">
              <Link to={`/worksheets/${w.id}`} className="list-title">
                {w.title}
              </Link>
              <span className="muted small">{worksheetTypeLabel(w.worksheet_type)}</span>
            </li>
          ))}
        </ul>
      </section>
    </article>
  )
}
