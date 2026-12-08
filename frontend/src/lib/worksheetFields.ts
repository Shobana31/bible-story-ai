// How each worksheet type's items are edited, and the checks run before saving.

import type { WorksheetItem, WorksheetType } from '../api/types'

export interface FieldDef {
  key: string
  label: string
  kind: 'text' | 'textarea' | 'options' | 'answer-of-options' | 'true-false'
  readOnly?: boolean
  hint?: string
}

export const ITEM_FIELDS: Record<WorksheetType, FieldDef[]> = {
  fill_in_blanks: [
    { key: 'sentence', label: 'Sentence', kind: 'textarea', hint: 'Mark the blank with ___' },
    { key: 'answer', label: 'Answer', kind: 'text' },
  ],
  match_following: [
    { key: 'left', label: 'Left', kind: 'text' },
    { key: 'right', label: 'Matches', kind: 'text' },
  ],
  multiple_choice: [
    { key: 'prompt', label: 'Question', kind: 'textarea' },
    { key: 'options', label: 'Options (one per line)', kind: 'options' },
    { key: 'answer', label: 'Correct option', kind: 'answer-of-options' },
  ],
  true_false: [
    { key: 'statement', label: 'Statement', kind: 'textarea' },
    { key: 'answer', label: 'Answer', kind: 'true-false' },
  ],
  word_search: [{ key: 'word', label: 'Word', kind: 'text', hint: '3–12 letters' }],
  verse_tracing: [
    { key: 'reference', label: 'Reference', kind: 'text', readOnly: true },
    { key: 'text', label: 'Verse (from the Bible database)', kind: 'textarea', readOnly: true },
  ],
  handwriting: [{ key: 'text', label: 'Line to copy', kind: 'textarea' }],
  coloring: [
    { key: 'scene', label: 'Scene to draw', kind: 'textarea' },
    { key: 'caption', label: 'Caption', kind: 'text' },
  ],
}

/** Scripture items are never edited, added or removed by hand. */
export const isLocked = (type: WorksheetType) => type === 'verse_tracing'

export function emptyItem(type: WorksheetType): WorksheetItem {
  switch (type) {
    case 'multiple_choice':
      return { prompt: '', options: ['', ''], answer: '' }
    case 'true_false':
      return { statement: '', answer: 'True' }
    default:
      return Object.fromEntries(ITEM_FIELDS[type].map((f) => [f.key, '']))
  }
}

const str = (v: unknown) => (typeof v === 'string' ? v : v == null ? '' : String(v))

/** Problems that would make a bad worksheet, keyed by item index (-1 for the whole sheet). */
export function validateItems(type: WorksheetType, items: WorksheetItem[]): Map<number, string> {
  const problems = new Map<number, string>()
  if (items.length === 0) problems.set(-1, 'Add at least one item.')
  if (items.length > 50) problems.set(-1, 'A worksheet can have at most 50 items.')
  items.forEach((item, i) => {
    const empty = ITEM_FIELDS[type].find(
      (f) => f.kind !== 'options' && !f.readOnly && !str(item[f.key]).trim(),
    )
    if (empty) {
      problems.set(i, `${empty.label} is empty.`)
      return
    }
    if (type === 'fill_in_blanks' && !str(item.sentence).includes('___')) {
      problems.set(i, 'The sentence needs a blank (___).')
    }
    if (type === 'word_search' && !/^[A-Za-z]{3,12}$/.test(str(item.word))) {
      problems.set(i, 'Words must be 3–12 letters, no spaces.')
    }
    if (type === 'multiple_choice') {
      const options = Array.isArray(item.options)
        ? item.options.map(str).filter((o) => o.trim())
        : []
      if (options.length < 2) problems.set(i, 'Give at least two options.')
      else if (new Set(options).size !== options.length)
        problems.set(i, 'Options must be different.')
      else if (!options.includes(str(item.answer))) problems.set(i, 'Pick the correct option.')
    }
  })
  return problems
}
