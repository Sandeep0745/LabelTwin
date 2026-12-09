// Mirrors apps/api/labeltwin_api/routes/change_prompts.py (FR-69, ADR-042). A plain sentence becomes
// a proposed change with the values before and after; it never changes, commits or drafts anything.
import { MUTATE, json } from './labels'
import type { PromptFinding } from './labelPrompts'

export type ReadingSource = 'AGREE' | 'FIXED_ONLY' | 'AI_ONLY' | 'DISAGREE'
export type FactValue = string | number | boolean | null

export interface FactRow {
  fact: string
  after: FactValue
  fixed: FactValue
  ai: FactValue
  source: ReadingSource
  before: Record<string, FactValue> // per SKU, the value in effect today
}

export interface ChangePrompt {
  id: string
  text: string
  provider_kind: 'NULL' | 'LIVE' | 'RECORDED'
  provider_label: string
  model: string | null
  prompt_version: string
  decision: 'PROPOSED' | 'NO_CHANGE' | 'UNCLEAR' | 'NOT_POSSIBLE'
  product_id: string | null
  skus: string[]
  skus_source: ReadingSource | null
  rows: FactRow[]
  change: Record<string, unknown> | null
  findings: PromptFinding[]
  ignored: string[]
  ai: { decision: 'OK' | 'REJECTED' | 'ABSTAINED'; rationale: string; findings: PromptFinding[] } | null
  created_by: string
  change_id: string | null
}

export const fetchChangePrompts = async () =>
  json<{ prompts: ChangePrompt[]; notice: string }>(await fetch('/api/v1/change-prompts'))

export async function readChange(text: string): Promise<ChangePrompt> {
  return json<ChangePrompt>(
    await fetch('/api/v1/change-prompts', { method: 'POST', headers: MUTATE, body: JSON.stringify({ text }) }),
  )
}
