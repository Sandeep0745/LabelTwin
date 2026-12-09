// Mirrors apps/api/labeltwin_api/routes/phrase_drafts.py (FR-64, ADR-034). AI drafts wording for
// one library phrase; a person adopts it as a DRAFT (labels using it are blocked) and an RA who did
// not adopt it approves the exact text. AI never approves or releases anything.
import { MUTATE, json } from './labels'

export interface Finding {
  code: string
  severity: 'reject' | 'info'
  detail: string
}

// One try of the writer loop (ADR-047); for a translation, also what the model read in it.
export interface DraftRound {
  no: number
  provider_kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  text: string | null
  decision: 'NEEDS_REVIEW' | 'REJECTED' | 'ABSTAINED'
  problems: { code: string; detail: string }[]
  back: { provider_kind: string; text: string | null; verdict: 'NO_DIFFERENCE_FOUND' | 'REVIEW' | 'NOT_CHECKED' } | null
}

export interface PhraseDraft {
  id: string
  phrase_key: string
  language: string
  status: 'PROPOSED' | 'ADOPTED' | 'APPROVED' | 'WITHDRAWN' | 'DISMISSED'
  decision: 'NEEDS_REVIEW' | 'REJECTED' | 'ABSTAINED'
  provider_kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  provider_label: string
  model: string | null
  prompt_version: string
  prompt_hash: string
  grounding: { ref: string; chars: number }[]
  proposed_text: string | null
  rationale: string
  source_quote: string
  findings: Finding[]
  rounds: DraftRound[] // empty for drafts from before the loop
  shown_round: number | null
  max_rounds: number
  translation_check: { verdict: string; findings: { check_id: string; severity: string; message: string }[] } | null
  current: { text: string; status: string } | null
  note: string | null
  created_by: string
  created_at: string
  adopted_text: string | null
  adopted_text_sha256: string | null
  edited: boolean
  adopted_by: string | null
  approved_by: string | null
  closed_by: string | null
  close_reason: string | null
}

export interface LibraryText {
  text: string
  status: string
  reviewed_by: string | null
  reviewer_kind: string
  draft_id: string | null
}

export interface PhraseDraftList {
  phrases: { key: string; purpose: string; grounding: string[]; translations: Record<string, LibraryText> }[]
  languages: string[]
  drafts: PhraseDraft[]
  ai: { mode: string; live_calls_today: number; daily_cap: number; prompt_version: string }
  notice: string
}

const BASE = '/api/v1/phrase-drafts'

export async function fetchPhraseDrafts(): Promise<PhraseDraftList> {
  return json<PhraseDraftList>(await fetch(BASE))
}

async function post(path: string, body: unknown): Promise<PhraseDraft> {
  return json<PhraseDraft>(await fetch(`${BASE}${path}`, { method: 'POST', headers: MUTATE, body: JSON.stringify(body) }))
}

export const requestDraft = (phrase_key: string, language: string, note: string) => post('', { phrase_key, language, note })
export const adoptDraft = (id: string, text?: string) => post(`/${id}/adopt`, text === undefined ? {} : { text })
export const approveDraft = (id: string, reason: string, text_sha256: string) => post(`/${id}/approve`, { reason, text_sha256 })
export const withdrawDraft = (id: string, reason: string) => post(`/${id}/withdraw`, { reason })
export const dismissDraft = (id: string, reason: string) => post(`/${id}/dismiss`, { reason })
