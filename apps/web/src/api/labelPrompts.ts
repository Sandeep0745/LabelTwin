// Mirrors apps/api/labeltwin_api/routes/label_prompts.py (FR-66, ADR-036). A plain-language
// request is read into the Label Studio form; it never drafts, writes label text or approves.
import { MUTATE, json } from './labels'

export type FieldSource = 'AGREE' | 'FIXED_ONLY' | 'AI_ONLY' | 'DISAGREE' | 'IMPLIED' | 'NONE'

export interface PromptField {
  value: string | null
  fixed: string | null
  ai: string | null
  source: FieldSource
}

export interface PromptFinding {
  code: string
  severity: 'info' | 'review' | 'reject'
  detail: string
}

export interface LabelPrompt {
  id: string
  text: string
  provider_kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  provider_label: string
  model: string | null
  prompt_version: string
  prompt_hash: string
  decision: 'RESOLVED' | 'AMBIGUOUS' | 'NOT_FOUND' | 'UNCLEAR'
  variant_id: string | null
  candidates: string[]
  change_id: string | null
  fields: Record<string, PromptField>
  findings: PromptFinding[]
  ignored: string[]
  ai: { decision: 'OK' | 'REJECTED' | 'ABSTAINED'; rationale: string; findings: PromptFinding[] } | null
  created_by: string
  created_at: string
  used_revision_id: string | null
  used_by: string | null
  used_at: string | null
  notice?: string
}

export interface PromptListing {
  prompts: LabelPrompt[]
  catalogue: { skus: string[]; pack_levels: string[]; markets: Record<string, string[]> }
  ai: { mode: string; live_calls_today: number; daily_cap: number; prompt_version: string }
  notice: string
}

export const fetchPrompts = async () => json<PromptListing>(await fetch('/api/v1/label-prompts'))

export async function readPrompt(text: string): Promise<LabelPrompt> {
  return json<LabelPrompt>(
    await fetch('/api/v1/label-prompts', { method: 'POST', headers: MUTATE, body: JSON.stringify({ text }) }),
  )
}
