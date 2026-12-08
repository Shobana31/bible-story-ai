import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  deleteWorksheet,
  generateWorksheet,
  getStory,
  getWorksheet,
  listStories,
  listWorksheets,
  updateWorksheet,
  worksheetPdf,
} from '../api/endpoints'
import type { PageSize, Worksheet, WorksheetItem, WorksheetType } from '../api/types'
import { EmptyState, ErrorMessage, GeneratingPanel, Spinner } from '../components/ui'
import { formatDate, HAS_ANSWER_KEY, WORKSHEET_TYPES, worksheetTypeLabel } from '../lib/labels'
import {
  emptyItem,
  isLocked,
  ITEM_FIELDS,
  validateItems,
  type FieldDef,
} from '../lib/worksheetFields'

// --- choose a type and generate -------------------------------------------------

export function NewWorksheetPage() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const storyId = Number(params.get('story')) || undefined
  const [type, setType] = useState<WorksheetType | null>(null)
  const [answerKey, setAnswerKey] = useState(true)

  const story = useQuery({
    queryKey: ['story', storyId],
    queryFn: () => getStory(storyId!),
    enabled: !!storyId,
  })
  const stories = useQuery({
    queryKey: ['stories', { all: true }],
    queryFn: () => listStories(),
    enabled: !storyId,
  })

  const generate = useMutation({
    mutationFn: () => generateWorksheet(storyId!, type!, answerKey),
    onSuccess: (worksheet) => {
      queryClient.setQueryData(['worksheet', worksheet.id], worksheet)
      queryClient.invalidateQueries({ queryKey: ['worksheets'] })
      navigate(`/worksheets/${worksheet.id}`)
    },
  })

  if (!storyId) {
    return (
      <section data-testid="new-worksheet-page">
        <h1>New worksheet</h1>
        <p className="muted">Worksheets are made from one of your stories. Pick one:</p>
        {stories.isPending && <Spinner label="Loading stories…" />}
        <ErrorMessage error={stories.error} />
        {stories.data?.count === 0 && (
          <EmptyState title="You have no stories yet." testId="worksheet-needs-story">
            <Link to="/stories/new" className="btn btn-primary">
              Make a story first
            </Link>
          </EmptyState>
        )}
        <ul className="list" data-testid="worksheet-story-choices">
          {stories.data?.results.map((s) => (
            <li key={s.id} className="list-item">
              <button
                type="button"
                className="link-button list-title"
                onClick={() => setParams({ story: String(s.id) })}
                data-testid="worksheet-story-choice"
              >
                {s.title}
              </button>
              <span className="muted small">
                {s.bible_reference} · ages {s.age_group}
              </span>
            </li>
          ))}
        </ul>
      </section>
    )
  }

  if (generate.isPending) {
    return (
      <section data-testid="new-worksheet-page">
        <h1>New worksheet</h1>
        <GeneratingPanel
          what={`${worksheetTypeLabel(type!).toLowerCase()} worksheet`}
          testId="worksheet-generating"
        />
      </section>
    )
  }

  return (
    <section data-testid="new-worksheet-page">
      <h1>New worksheet</h1>
      {story.data && (
        <p className="muted" data-testid="worksheet-story">
          From <Link to={`/stories/${story.data.id}`}>{story.data.title}</Link> ·{' '}
          {story.data.bible_reference} · ages {story.data.age_group}
        </p>
      )}
      <ErrorMessage error={story.error} />

      <section className="card step">
        <h2>Choose a worksheet type</h2>
        <div className="type-grid" data-testid="worksheet-types">
          {WORKSHEET_TYPES.map((t) => (
            <button
              key={t.value}
              type="button"
              className={`type-tile ${type === t.value ? 'selected' : ''}`}
              aria-pressed={type === t.value}
              onClick={() => setType(t.value)}
              data-testid={`worksheet-type-${t.value}`}
            >
              <span className="type-symbol" aria-hidden="true">
                {t.symbol}
              </span>
              <span className="choice-title">{t.label}</span>
              <span className="muted small">{t.description}</span>
            </button>
          ))}
        </div>
        {(!type || HAS_ANSWER_KEY.has(type)) && (
          <label className="checkbox">
            <input
              type="checkbox"
              checked={answerKey}
              onChange={(e) => setAnswerKey(e.target.checked)}
              data-testid="answer-key-checkbox"
            />
            Include an answer key page
          </label>
        )}
      </section>

      <ErrorMessage error={generate.error} testId="generate-error" />
      <div className="actions">
        <button
          type="button"
          className="btn btn-primary btn-large"
          disabled={!type || !story.data}
          onClick={() => generate.mutate()}
          data-testid="generate-worksheet-button"
        >
          Generate worksheet
        </button>
      </div>
    </section>
  )
}

// --- list ------------------------------------------------------------------------

export function WorksheetsPage() {
  const [params, setParams] = useSearchParams()
  const type = (params.get('type') ?? '') as WorksheetType | ''
  const page = Number(params.get('page') ?? 1)
  const worksheets = useQuery({
    queryKey: ['worksheets', { type, page }],
    queryFn: () => listWorksheets({ worksheet_type: type || undefined, page }),
    placeholderData: keepPreviousData,
  })

  return (
    <section data-testid="worksheets-page">
      <div className="page-header">
        <h1>My worksheets</h1>
        <Link to="/worksheets/new" className="btn btn-primary" data-testid="new-worksheet-link">
          New worksheet
        </Link>
      </div>
      <div className="toolbar">
        <select
          value={type}
          onChange={(e) => setParams(e.target.value ? { type: e.target.value } : {})}
          aria-label="Worksheet type"
          data-testid="worksheets-type-filter"
        >
          <option value="">All types</option>
          {WORKSHEET_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </div>
      {worksheets.isPending && <Spinner label="Loading worksheets…" />}
      <ErrorMessage error={worksheets.error} />
      {worksheets.data?.count === 0 && (
        <EmptyState
          title={type ? 'No worksheets of this type.' : 'No worksheets yet.'}
          testId="worksheets-empty"
        >
          <Link to="/stories" className="btn btn-primary">
            Pick a story to start
          </Link>
        </EmptyState>
      )}
      <ul className="list" data-testid="worksheets-list">
        {worksheets.data?.results.map((w) => (
          <li key={w.id} className="list-item" data-testid="worksheet-row" data-worksheet-id={w.id}>
            <Link to={`/worksheets/${w.id}`} className="list-title">
              {w.title}
            </Link>
            <span className="muted small">
              {worksheetTypeLabel(w.worksheet_type)} · {w.bible_reference} ·{' '}
              {formatDate(w.created_at)}
            </span>
          </li>
        ))}
      </ul>
      {worksheets.data && (worksheets.data.next || worksheets.data.previous) && (
        <div className="pager">
          <button
            type="button"
            className="btn btn-ghost btn-small"
            disabled={!worksheets.data.previous}
            onClick={() => setParams({ ...(type ? { type } : {}), page: String(page - 1) })}
          >
            Previous
          </button>
          <span className="muted small">Page {page}</span>
          <button
            type="button"
            className="btn btn-ghost btn-small"
            disabled={!worksheets.data.next}
            onClick={() => setParams({ ...(type ? { type } : {}), page: String(page + 1) })}
          >
            Next
          </button>
        </div>
      )}
    </section>
  )
}

// --- preview and editor -------------------------------------------------------------

interface Draft {
  title: string
  instructions: string
  include_answer_key: boolean
  content: WorksheetItem[]
}

const draftOf = (w: Worksheet): Draft => ({
  title: w.title,
  instructions: w.instructions,
  include_answer_key: w.include_answer_key,
  content: structuredClone(w.content),
})

const str = (v: unknown) => (typeof v === 'string' ? v : v == null ? '' : String(v))

function ItemField({
  field,
  item,
  index,
  onChange,
}: {
  field: FieldDef
  item: WorksheetItem
  index: number
  onChange: (value: unknown) => void
}) {
  const testId = `item-${index}-${field.key}`
  const options = Array.isArray(item.options) ? item.options.map(str) : []
  let control
  switch (field.kind) {
    case 'textarea':
      control = (
        <textarea
          rows={2}
          value={str(item[field.key])}
          readOnly={field.readOnly}
          onChange={(e) => onChange(e.target.value)}
          data-testid={testId}
        />
      )
      break
    case 'options':
      control = (
        <textarea
          rows={Math.max(2, options.length)}
          value={options.join('\n')}
          onChange={(e) => onChange(e.target.value.split('\n'))}
          data-testid={testId}
        />
      )
      break
    case 'answer-of-options':
      control = (
        <select
          value={str(item.answer)}
          onChange={(e) => onChange(e.target.value)}
          data-testid={testId}
        >
          <option value="">Choose…</option>
          {options
            .filter((o) => o.trim())
            .map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
        </select>
      )
      break
    case 'true-false':
      control = (
        <select
          value={str(item.answer)}
          onChange={(e) => onChange(e.target.value)}
          data-testid={testId}
        >
          <option value="True">True</option>
          <option value="False">False</option>
        </select>
      )
      break
    default:
      control = (
        <input
          value={str(item[field.key])}
          readOnly={field.readOnly}
          onChange={(e) => onChange(e.target.value)}
          data-testid={testId}
        />
      )
  }
  return (
    <label className={field.readOnly ? 'readonly' : ''}>
      <span>
        {field.label}
        {field.hint && <span className="muted small"> · {field.hint}</span>}
      </span>
      {control}
    </label>
  )
}

function usePdfPreview(id: number, pageSize: PageSize, version: string) {
  const pdf = useQuery({
    queryKey: ['worksheet-pdf', id, pageSize, version],
    queryFn: () => worksheetPdf(id, pageSize),
    staleTime: Infinity,
    gcTime: 0,
  })
  const url = useMemo(() => (pdf.data ? URL.createObjectURL(pdf.data) : undefined), [pdf.data])
  // Free the previous PDF's memory when a new one replaces it or the page closes.
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url)
    },
    [url],
  )
  return { url, pdf }
}

export function WorksheetPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const worksheet = useQuery({ queryKey: ['worksheet', id], queryFn: () => getWorksheet(id) })
  const [draft, setDraft] = useState<Draft | null>(null)
  const [pageSize, setPageSize] = useState<PageSize>('letter')
  const [savedMessage, setSavedMessage] = useState(false)
  const [downloadError, setDownloadError] = useState<unknown>(null)
  const loadedFor = useRef<string | null>(null)

  // Start editing from the server copy (again after each save).
  useEffect(() => {
    if (worksheet.data && loadedFor.current !== worksheet.data.updated_at) {
      loadedFor.current = worksheet.data.updated_at
      setDraft(draftOf(worksheet.data))
    }
  }, [worksheet.data])

  const { url: pdfUrl, pdf } = usePdfPreview(id, pageSize, worksheet.data?.updated_at ?? '')

  const save = useMutation({
    mutationFn: (d: Draft) => updateWorksheet(id, d),
    onSuccess: (updated) => {
      queryClient.setQueryData(['worksheet', id], updated)
      queryClient.invalidateQueries({ queryKey: ['worksheets'] })
      setSavedMessage(true)
      setTimeout(() => setSavedMessage(false), 2500)
    },
  })
  const remove = useMutation({
    mutationFn: () => deleteWorksheet(id),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ['worksheet', id] })
      queryClient.invalidateQueries({ queryKey: ['worksheets'] })
      navigate('/worksheets')
    },
  })

  if (worksheet.isPending || (worksheet.data && !draft))
    return <Spinner label="Loading worksheet…" />
  if (worksheet.error) return <ErrorMessage error={worksheet.error} testId="worksheet-error" />
  const w = worksheet.data!
  const d = draft!
  const type = w.worksheet_type
  const locked = isLocked(type)
  const dirty = JSON.stringify(d) !== JSON.stringify(draftOf(w))
  const problems = validateItems(type, d.content)

  const setItem = (index: number, key: string, value: unknown) =>
    setDraft({
      ...d,
      content: d.content.map((item, i) => (i === index ? { ...item, [key]: value } : item)),
    })
  const moveItem = (index: number, by: number) => {
    const content = [...d.content]
    const [item] = content.splice(index, 1)
    content.splice(index + by, 0, item)
    setDraft({ ...d, content })
  }

  async function download() {
    setDownloadError(null)
    let blob: Blob
    try {
      blob = await worksheetPdf(id, pageSize)
    } catch (err) {
      setDownloadError(err)
      return
    }
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `worksheet-${id}-${type.replace(/_/g, '-')}-${pageSize}.pdf`
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }

  return (
    <article data-testid="worksheet-page" data-worksheet-id={w.id}>
      <div className="page-header">
        <div>
          <p className="muted small">
            <span className="badge" data-testid="worksheet-type">
              {worksheetTypeLabel(type)}
            </span>{' '}
            from <Link to={`/stories/${w.story}`}>{w.story_title}</Link> · {w.bible_reference} (
            {w.translation})
          </p>
          <h1 data-testid="worksheet-title">{w.title}</h1>
        </div>
        <button
          type="button"
          className="btn btn-danger-ghost"
          onClick={() => {
            if (window.confirm('Delete this worksheet?')) remove.mutate()
          }}
          data-testid="delete-worksheet"
        >
          Delete
        </button>
      </div>
      <ErrorMessage error={remove.error} />

      <div className="editor-layout">
        {/* Editor ---------------------------------------------------------- */}
        <section className="card editor" data-testid="worksheet-editor">
          <h2>Edit</h2>
          <label>
            Title
            <input
              value={d.title}
              onChange={(e) => setDraft({ ...d, title: e.target.value })}
              data-testid="edit-title"
            />
          </label>
          <label>
            Instructions
            <textarea
              rows={2}
              value={d.instructions}
              onChange={(e) => setDraft({ ...d, instructions: e.target.value })}
              data-testid="edit-instructions"
            />
          </label>
          {HAS_ANSWER_KEY.has(type) && (
            <label className="checkbox">
              <input
                type="checkbox"
                checked={d.include_answer_key}
                onChange={(e) => setDraft({ ...d, include_answer_key: e.target.checked })}
                data-testid="edit-answer-key"
              />
              Include the answer key page
            </label>
          )}

          {locked && (
            <p className="alert alert-info small" data-testid="scripture-locked">
              The verse comes from the Bible database, so it can't be edited here.
            </p>
          )}

          <ol className="items" data-testid="worksheet-items">
            {d.content.map((item, index) => (
              <li
                key={index}
                className={`item ${problems.has(index) ? 'item-invalid' : ''}`}
                data-testid="worksheet-item"
              >
                <div className="item-fields">
                  {ITEM_FIELDS[type].map((field) => (
                    <ItemField
                      key={field.key}
                      field={field}
                      item={item}
                      index={index}
                      onChange={(value) => setItem(index, field.key, value)}
                    />
                  ))}
                </div>
                {problems.has(index) && (
                  <p className="field-error" data-testid={`item-${index}-problem`}>
                    {problems.get(index)}
                  </p>
                )}
                {!locked && (
                  <div className="item-actions">
                    <button
                      type="button"
                      className="btn btn-ghost btn-small"
                      disabled={index === 0}
                      onClick={() => moveItem(index, -1)}
                      aria-label="Move up"
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-small"
                      disabled={index === d.content.length - 1}
                      onClick={() => moveItem(index, 1)}
                      aria-label="Move down"
                    >
                      ↓
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger-ghost btn-small"
                      onClick={() =>
                        setDraft({ ...d, content: d.content.filter((_, i) => i !== index) })
                      }
                      data-testid={`item-${index}-remove`}
                    >
                      Remove
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ol>
          {problems.has(-1) && <p className="field-error">{problems.get(-1)}</p>}
          {!locked && (
            <button
              type="button"
              className="btn btn-ghost"
              disabled={d.content.length >= 50}
              onClick={() => setDraft({ ...d, content: [...d.content, emptyItem(type)] })}
              data-testid="add-item"
            >
              + Add item
            </button>
          )}

          <ErrorMessage error={save.error} testId="save-error" />
          <div className="actions">
            <button
              type="button"
              className="btn btn-ghost"
              disabled={!dirty || save.isPending}
              onClick={() => setDraft(draftOf(w))}
              data-testid="reset-changes"
            >
              Undo changes
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={!dirty || problems.size > 0 || !d.title.trim() || save.isPending}
              onClick={() => save.mutate(d)}
              data-testid="save-worksheet"
            >
              {save.isPending ? 'Saving…' : 'Save changes'}
            </button>
            {savedMessage && (
              <span className="ok small" role="status" data-testid="saved-message">
                Saved
              </span>
            )}
          </div>
        </section>

        {/* PDF preview -------------------------------------------------------- */}
        <section className="card preview" data-testid="pdf-preview">
          <div className="section-header">
            <h2>Printable PDF</h2>
            <div className="segmented" role="group" aria-label="Paper size">
              {(['letter', 'a4'] as PageSize[]).map((size) => (
                <button
                  key={size}
                  type="button"
                  className={pageSize === size ? 'active' : ''}
                  aria-pressed={pageSize === size}
                  onClick={() => setPageSize(size)}
                  data-testid={`page-size-${size}`}
                >
                  {size === 'a4' ? 'A4' : 'Letter'}
                </button>
              ))}
            </div>
          </div>
          {dirty && (
            <p className="alert alert-info small" data-testid="unsaved-note">
              Save your changes to see them in the PDF.
            </p>
          )}
          {pdf.isFetching && <Spinner label="Rendering PDF…" testId="pdf-loading" />}
          <ErrorMessage error={pdf.error} testId="pdf-error" />
          {pdfUrl && !pdf.isFetching && (
            <iframe
              title="Worksheet PDF preview"
              src={pdfUrl}
              className="pdf-frame"
              data-testid="pdf-frame"
            />
          )}
          <button
            type="button"
            className="btn btn-primary"
            onClick={download}
            data-testid="download-pdf"
          >
            Download PDF ({pageSize === 'a4' ? 'A4' : 'Letter'})
          </button>
          <ErrorMessage error={downloadError} testId="download-error" />
          {w.copyright_notice && (
            <p className="copyright" data-testid="worksheet-copyright">
              {w.copyright_notice}
            </p>
          )}
        </section>
      </div>
    </article>
  )
}
