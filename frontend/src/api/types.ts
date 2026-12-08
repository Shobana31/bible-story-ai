// Response and request shapes, matching the backend's OpenAPI schema (/api/schema/).

export type TranslationCode = 'KJV' | 'BSB' | 'NKJV'
export type OutputType = 'story_only' | 'story_and_questions' | 'full_lesson'
export type ReadingLevel = 'beginner' | 'intermediate' | 'advanced'
export type Role = 'parent' | 'teacher'
export type WorksheetType =
  | 'fill_in_blanks'
  | 'match_following'
  | 'multiple_choice'
  | 'true_false'
  | 'word_search'
  | 'verse_tracing'
  | 'handwriting'
  | 'coloring'
export type PageSize = 'letter' | 'a4'

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface Health {
  status: 'ok' | 'degraded'
  database: 'ok' | 'unavailable'
  default_translation: string
  ai_provider: string
}

export interface User {
  id: number
  email: string
  first_name: string
  last_name: string
  role: Role
  date_joined: string
}

export interface Tokens {
  access: string
  refresh: string
}

export interface RegisterRequest {
  email: string
  password: string
  first_name?: string
  last_name?: string
  role?: Role
}

export interface AgeGroup {
  code: string
  label: string
  min_age: number
  max_age: number
  default_reading_level: ReadingLevel
  max_sentence_words: number
  guidance?: string
}

export interface Translation {
  code: TranslationCode
  name: string
  verse_count: number
  is_default: boolean
  is_fallback: boolean
  copyright_notice: string
}

export interface CuratedStory {
  title: string
  reference: string
  book: string
  testament: 'OT' | 'NT'
}

export interface ReferenceCheck {
  reference: string
  book: string
  testament: 'OT' | 'NT'
  chapters: number[]
  verse_count: number
}

export interface PassageVerse {
  chapter: number
  verse: number
  text: string
}

export interface Scripture {
  reference: string
  translation: TranslationCode
  requested_translation: TranslationCode
  fell_back: boolean
  note: string
  copyright_notice: string
  verses: PassageVerse[]
}

export interface Question {
  id: number
  question_type: 'mcq' | 'short_answer' | 'true_false' | 'discussion'
  prompt: string
  options?: string[] | null
  answer?: string
  order: number
}

export interface Activity {
  kind: 'game' | 'craft' | 'drama' | 'song' | 'prayer'
  title: string
  instructions: string
  materials: string[]
  minutes: number
}

export interface LessonPlan {
  objective: string
  steps: { title: string; minutes: number; description: string }[]
}

export interface StoryListItem {
  id: number
  title: string
  bible_reference: string
  translation: TranslationCode
  age_group: string
  reading_level: ReadingLevel
  output_type: OutputType
  created_at: string
}

export interface Story extends StoryListItem {
  requested_translation?: TranslationCode | ''
  scripture: Scripture | null
  story_text: string
  moral_lesson: string
  memory_verse_reference?: string
  memory_verse_text?: string
  questions: Question[]
  activities: Activity[]
  lesson_plan: LessonPlan | null
  copyright_notice: string
  ai_request?: number | null
  updated_at: string
}

export interface StoryGenerateRequest {
  bible_reference: string
  age_group: string
  translation?: TranslationCode
  reading_level?: ReadingLevel
  output_type?: OutputType
}

export type WorksheetItem = Record<string, unknown>

export interface Worksheet {
  id: number
  story: number
  story_title: string
  bible_reference: string
  translation: TranslationCode
  worksheet_type: WorksheetType
  title: string
  instructions: string
  content: WorksheetItem[]
  include_answer_key: boolean
  copyright_notice: string
  ai_request: number | null
  created_at: string
  updated_at: string
}

export interface WorksheetUpdate {
  title?: string
  instructions?: string
  content?: WorksheetItem[]
  include_answer_key?: boolean
}
