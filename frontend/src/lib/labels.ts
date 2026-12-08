import type { OutputType, ReadingLevel, WorksheetType } from '../api/types'

export const OUTPUT_TYPES: { value: OutputType; label: string; description: string }[] = [
  {
    value: 'story_only',
    label: 'Story only',
    description: 'A retelling of the passage and a memory verse.',
  },
  {
    value: 'story_and_questions',
    label: 'Story and questions',
    description: 'Adds comprehension, multiple-choice and true/false questions.',
  },
  {
    value: 'full_lesson',
    label: 'Full lesson',
    description: 'Adds discussion questions, activities and a timed lesson plan.',
  },
]

export const READING_LEVELS: { value: ReadingLevel; label: string }[] = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'intermediate', label: 'Intermediate' },
  { value: 'advanced', label: 'Advanced' },
]

export interface WorksheetTypeInfo {
  value: WorksheetType
  label: string
  description: string
  symbol: string
}

export const WORKSHEET_TYPES: WorksheetTypeInfo[] = [
  {
    value: 'fill_in_blanks',
    label: 'Fill in the blanks',
    description: 'Sentences from the story with a word bank.',
    symbol: '_ _',
  },
  {
    value: 'match_following',
    label: 'Match the following',
    description: 'Draw lines between matching pairs.',
    symbol: '⇄',
  },
  {
    value: 'multiple_choice',
    label: 'Multiple choice',
    description: 'Questions with lettered answers to circle.',
    symbol: 'A B C',
  },
  {
    value: 'true_false',
    label: 'True or false',
    description: 'Statements to mark True or False.',
    symbol: '✓ ✗',
  },
  {
    value: 'word_search',
    label: 'Word search',
    description: 'Find story words in a letter grid.',
    symbol: '▦',
  },
  {
    value: 'verse_tracing',
    label: 'Bible verse tracing',
    description: 'Trace the memory verse in dotted letters.',
    symbol: '✎',
  },
  {
    value: 'handwriting',
    label: 'Handwriting practice',
    description: 'Copy short lines on handwriting guides.',
    symbol: 'Aa',
  },
  {
    value: 'coloring',
    label: 'Coloring activity',
    description: 'Draw and color a scene from the story.',
    symbol: '✿',
  },
]

/** Types whose PDF gets an answer-key page (the others have no right answers). */
export const HAS_ANSWER_KEY = new Set<WorksheetType>([
  'fill_in_blanks',
  'match_following',
  'multiple_choice',
  'true_false',
  'word_search',
])

export const worksheetTypeLabel = (type: WorksheetType) =>
  WORKSHEET_TYPES.find((t) => t.value === type)?.label ?? type

export const outputTypeLabel = (type: OutputType) =>
  OUTPUT_TYPES.find((t) => t.value === type)?.label ?? type

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}
