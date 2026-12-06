// Mirrors apps/api/labeltwin_api/routes/translations.py (FR-47, ADR-031). Read-only consistency
// check across languages: never a translation approval.
import { MUTATE, json } from './labels'

export type Severity = 'blocking' | 'review' | 'info'

export interface TranslationFinding {
  check_id: string
  severity: Severity
  language: string | null
  item: string
  message: string
  expected: unknown
  actual: unknown
}

export interface GlossaryTerm {
  key: string
  en: string[]
  de?: string[]
  fr?: string[]
  avoid: Record<string, string[]>
  source: string
}

interface ReportBase {
  verdict: 'BLOCKED' | 'REVIEW_REQUIRED' | 'SELECTED_CHECKS_PASSED'
  checker_version: string
  languages: string[]
  counts: Record<Severity, number>
  findings: TranslationFinding[]
  glossary: { reviewer_kind: string; written_by: string; invariant: string[]; terms: GlossaryTerm[] }
  notice: string
}

export interface LibraryReport extends ReportBase {
  matrix: Record<string, Record<string, string>>
  needed: Record<string, string[]>
  variants_planned: number
}

export interface LabelSetReport extends ReportBase {
  rows: { element_key: string; kind: string; texts: Record<string, string | null> }[]
  sku: string
  pack_level: string
  market: string
  change_id: string | null
  requirements_as_of: string | null
}

export interface CandidateReport extends ReportBase {
  phrase_key: string
  language: string
  text: string
  source_text: string
  current_text: string | null
  current_status: string | null
}

export const fetchLibraryCheck = async () => json<LibraryReport>(await fetch('/api/v1/translations/library'))

export async function fetchLabelSetCheck(sku: string, market: string, changeId?: string): Promise<LabelSetReport> {
  const q = new URLSearchParams({ sku, market, pack_level: 'unit' })
  if (changeId) q.set('change_id', changeId)
  return json<LabelSetReport>(await fetch(`/api/v1/translations/label-set?${q.toString()}`))
}

export async function checkCandidate(phraseKey: string, language: string, text: string): Promise<CandidateReport> {
  return json<CandidateReport>(
    await fetch('/api/v1/translations/check-candidate', {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify({ phrase_key: phraseKey, language, text }),
    }),
  )
}

// ---- FR-65 (ADR-035): AI back-translation, advisory ----

export interface BackTranslation {
  id: string
  phrase_key: string
  language: string
  source_text: string
  source_status: string
  english_text: string
  provider_kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  provider_label: string
  model: string | null
  prompt_version: string
  decision: 'OK' | 'REJECTED' | 'ABSTAINED'
  back_translation: string | null
  notes: string
  findings: { code: string; severity: string; detail: string }[]
  comparison: {
    verdict: 'NO_DIFFERENCE_FOUND' | 'REVIEW'
    checker_version: string
    findings: TranslationFinding[]
    segments: { op: 'same' | 'added' | 'removed'; text: string }[]
  } | null
  stale: boolean
  created_by: string
  created_at: string
}

export interface BackTranslationList {
  back_translations: BackTranslation[]
  notice: string
}

export async function fetchBackTranslations(phraseKey: string, language: string): Promise<BackTranslationList> {
  const q = new URLSearchParams({ phrase_key: phraseKey, language })
  return json<BackTranslationList>(await fetch(`/api/v1/translations/back-translations?${q.toString()}`))
}

export async function backTranslate(phraseKey: string, language: string): Promise<BackTranslation> {
  return json<BackTranslation>(
    await fetch('/api/v1/translations/back-translate', {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify({ phrase_key: phraseKey, language }),
    }),
  )
}
