import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import {
  checkReference,
  generateStory,
  getAgeGroups,
  getCuratedStories,
  getTranslations,
} from '../api/endpoints'
import type { OutputType, ReadingLevel, TranslationCode } from '../api/types'
import { ErrorMessage, GeneratingPanel, Spinner } from '../components/ui'
import { OUTPUT_TYPES, READING_LEVELS } from '../lib/labels'

const MAX_VERSES = 200

function useDebounced<T>(value: T, delay = 400): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

export function NewStoryPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [params] = useSearchParams()

  const [reference, setReference] = useState(params.get('reference') ?? '')
  const [storyFilter, setStoryFilter] = useState('')
  const [testament, setTestament] = useState<'all' | 'OT' | 'NT'>('all')
  const [ageGroup, setAgeGroup] = useState(params.get('age_group') ?? '')
  const [translation, setTranslation] = useState<TranslationCode | ''>('')
  const [outputType, setOutputType] = useState<OutputType>('story_and_questions')
  const [readingLevel, setReadingLevel] = useState<ReadingLevel | ''>('')

  const stories = useQuery({
    queryKey: ['curated-stories'],
    queryFn: getCuratedStories,
    staleTime: Infinity,
  })
  const ageGroups = useQuery({
    queryKey: ['age-groups'],
    queryFn: getAgeGroups,
    staleTime: Infinity,
  })
  const translations = useQuery({
    queryKey: ['translations'],
    queryFn: getTranslations,
    staleTime: Infinity,
  })

  const debouncedReference = useDebounced(reference.trim())
  const check = useQuery({
    queryKey: ['reference-check', debouncedReference],
    queryFn: () => checkReference(debouncedReference),
    enabled: debouncedReference.length > 1,
    retry: false,
  })

  const defaultTranslation = translations.data?.find((t) => t.is_default)
  const fallbackTranslation = translations.data?.find((t) => t.is_fallback)
  const chosenTranslation = translation || defaultTranslation?.code || 'NKJV'
  const chosen = translations.data?.find((t) => t.code === chosenTranslation)
  const selectedAgeGroup = ageGroups.data?.find((g) => g.code === ageGroup)

  const filteredStories = useMemo(() => {
    const needle = storyFilter.trim().toLowerCase()
    return (stories.data ?? []).filter(
      (s) =>
        (testament === 'all' || s.testament === testament) &&
        (!needle || `${s.title} ${s.reference}`.toLowerCase().includes(needle)),
    )
  }, [stories.data, storyFilter, testament])

  const generate = useMutation({
    mutationFn: generateStory,
    onSuccess: (story) => {
      queryClient.setQueryData(['story', story.id], story)
      queryClient.invalidateQueries({ queryKey: ['stories'] })
      navigate(`/stories/${story.id}`)
    },
  })

  const referenceIsCurrent = check.data && debouncedReference === reference.trim()
  const tooLong = Boolean(referenceIsCurrent && check.data && check.data.verse_count > MAX_VERSES)
  const canGenerate = Boolean(referenceIsCurrent && !tooLong && ageGroup && !generate.isPending)

  function submit() {
    if (!canGenerate || !check.data) return
    generate.mutate({
      bible_reference: check.data.reference,
      age_group: ageGroup,
      translation: chosenTranslation,
      output_type: outputType,
      ...(readingLevel ? { reading_level: readingLevel } : {}),
    })
  }

  if (generate.isPending) {
    return (
      <section data-testid="new-story-page">
        <h1>New story</h1>
        <GeneratingPanel
          what={`story for ${check.data?.reference ?? reference}`}
          testId="story-generating"
        />
      </section>
    )
  }

  return (
    <section data-testid="new-story-page">
      <h1>New story</h1>
      <p className="muted">
        Pick a passage and an age group. The story is written from the Bible text in the database.
      </p>

      {/* Step 1: passage ---------------------------------------------------- */}
      <section className="card step" data-testid="step-passage">
        <h2>
          <span className="step-number">1</span> Choose a Bible story
        </h2>
        <div className="toolbar">
          <input
            type="search"
            placeholder="Search stories…"
            value={storyFilter}
            onChange={(e) => setStoryFilter(e.target.value)}
            aria-label="Search stories"
            data-testid="story-search"
          />
          <div className="segmented" role="group" aria-label="Testament">
            {(['all', 'OT', 'NT'] as const).map((t) => (
              <button
                key={t}
                type="button"
                className={testament === t ? 'active' : ''}
                aria-pressed={testament === t}
                onClick={() => setTestament(t)}
                data-testid={`testament-${t}`}
              >
                {t === 'all' ? 'All' : t === 'OT' ? 'Old Testament' : 'New Testament'}
              </button>
            ))}
          </div>
        </div>
        {stories.isPending && <Spinner label="Loading stories…" />}
        <ErrorMessage error={stories.error} />
        <div className="story-grid" data-testid="curated-stories">
          {filteredStories.map((s) => (
            <button
              key={s.reference}
              type="button"
              className={`story-tile ${reference === s.reference ? 'selected' : ''}`}
              aria-pressed={reference === s.reference}
              onClick={() => setReference(s.reference)}
              data-testid="curated-story"
              data-reference={s.reference}
            >
              <span className="story-tile-title">{s.title}</span>
              <span className="muted small">{s.reference}</span>
            </button>
          ))}
          {stories.data && filteredStories.length === 0 && (
            <p className="muted" data-testid="curated-empty">
              No stories match. Type any passage below instead.
            </p>
          )}
        </div>

        <label className="reference-input">
          Or type any passage
          <input
            value={reference}
            onChange={(e) => setReference(e.target.value)}
            placeholder="e.g. Daniel 6, Luke 15:11-32, Ps 23"
            data-testid="reference-input"
          />
        </label>
        <div className="reference-status" aria-live="polite" data-testid="reference-status">
          {reference.trim().length > 1 &&
            (check.isFetching || debouncedReference !== reference.trim()) && (
              <span className="muted small">Checking…</span>
            )}
          {referenceIsCurrent && check.data && !check.isFetching && (
            <span className={tooLong ? 'field-error' : 'ok small'} data-testid="reference-valid">
              {tooLong
                ? `${check.data.reference} has ${check.data.verse_count} verses. Pick at most ${MAX_VERSES}.`
                : `✓ ${check.data.reference} · ${check.data.verse_count} verses`}
            </span>
          )}
          {check.error && debouncedReference === reference.trim() && !check.isFetching && (
            <span className="field-error" data-testid="reference-invalid">
              {check.error instanceof ApiError
                ? (check.error.field('reference') ?? check.error.message)
                : 'Not a valid reference.'}
            </span>
          )}
        </div>
      </section>

      {/* Step 2: age group -------------------------------------------------- */}
      <section className="card step" data-testid="step-age-group">
        <h2>
          <span className="step-number">2</span> Choose an age group
        </h2>
        {ageGroups.isPending && <Spinner label="Loading age groups…" />}
        <ErrorMessage error={ageGroups.error} />
        <div className="choice-grid">
          {ageGroups.data?.map((g) => (
            <button
              key={g.code}
              type="button"
              className={`choice ${ageGroup === g.code ? 'selected' : ''}`}
              aria-pressed={ageGroup === g.code}
              onClick={() => setAgeGroup(g.code)}
              data-testid={`age-group-${g.code}`}
            >
              <span className="choice-title">Ages {g.code}</span>
              <span className="muted small">
                {g.label.replace(/^Ages\s+\S+\s*\((.*)\)$/, '$1')}
              </span>
            </button>
          ))}
        </div>
        {selectedAgeGroup?.guidance && (
          <p className="muted small" data-testid="age-guidance">
            {selectedAgeGroup.guidance}
          </p>
        )}
      </section>

      {/* Step 3: options ---------------------------------------------------- */}
      <section className="card step" data-testid="step-options">
        <h2>
          <span className="step-number">3</span> Options
        </h2>
        <div className="form-row">
          <label>
            Translation
            <select
              value={chosenTranslation}
              onChange={(e) => setTranslation(e.target.value as TranslationCode)}
              data-testid="translation-select"
            >
              {translations.data?.map((t) => (
                <option key={t.code} value={t.code}>
                  {t.code} – {t.name}
                  {t.is_default ? ' (default)' : ''}
                </option>
              ))}
            </select>
          </label>
          <label>
            Reading level
            <select
              value={readingLevel}
              onChange={(e) => setReadingLevel(e.target.value as ReadingLevel | '')}
              data-testid="reading-level-select"
            >
              <option value="">
                Default for the age group
                {selectedAgeGroup ? ` (${selectedAgeGroup.default_reading_level})` : ''}
              </option>
              {READING_LEVELS.map((l) => (
                <option key={l.value} value={l.value}>
                  {l.label}
                </option>
              ))}
            </select>
          </label>
        </div>
        {chosen && chosen.verse_count === 0 && (
          <p className="alert alert-info small" data-testid="translation-fallback-note">
            {chosen.code} text isn't loaded on this server, so the passage will be shown in{' '}
            {fallbackTranslation?.code ?? 'the fallback translation'}.
          </p>
        )}
        {chosen?.copyright_notice && (
          <p className="copyright" data-testid="translation-notice">
            {chosen.copyright_notice}
          </p>
        )}

        <fieldset className="choice-grid" data-testid="output-types">
          <legend>What to make</legend>
          {OUTPUT_TYPES.map((t) => (
            <label key={t.value} className={`choice ${outputType === t.value ? 'selected' : ''}`}>
              <input
                type="radio"
                name="output_type"
                value={t.value}
                checked={outputType === t.value}
                onChange={() => setOutputType(t.value)}
                data-testid={`output-type-${t.value}`}
              />
              <span className="choice-title">{t.label}</span>
              <span className="muted small">{t.description}</span>
            </label>
          ))}
        </fieldset>
      </section>

      <ErrorMessage error={generate.error} testId="generate-error" />
      <div className="actions sticky-actions">
        <p className="muted small" data-testid="story-summary">
          {check.data && referenceIsCurrent ? check.data.reference : 'No passage chosen'} ·{' '}
          {ageGroup ? `ages ${ageGroup}` : 'no age group'} · {chosenTranslation}
        </p>
        <button
          type="button"
          className="btn btn-primary btn-large"
          disabled={!canGenerate}
          onClick={submit}
          data-testid="generate-story-button"
        >
          Generate story
        </button>
      </div>
    </section>
  )
}
