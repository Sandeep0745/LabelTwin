// Mirrors apps/api/labeltwin_api/routes/layout_suggestions.py (FR-67, ADR-039). A layout only says
// where the elements go; fixed checks accept or refuse it and a person picks one.
import { MUTATE, json } from './labels'

export interface LayoutOption {
  no: number
  source: 'STANDARD' | 'SEARCH' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  name: string
  reason: string
  round?: number | null // the model's try, from 1 (ADR-044)
  accepted: boolean
  problems: { code: string; detail: string }[]
  measured: { font_pt: number; min_font_pt: number; free_height_mm: number; lines_of_text: number } | null
  preview_hash: string | null
}

export interface LayoutRound {
  no: number
  provider_kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  decision: 'OK' | 'REJECTED' | 'ABSTAINED'
  detail: string
  accepted: number
}

export interface LayoutSuggestion {
  id: string
  variant_id: string
  change_id: string | null
  wish: string
  provider_kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'
  provider_label: string
  model: string | null
  prompt_version: string
  ai_decision: 'OK' | 'REJECTED' | 'ABSTAINED'
  ai_detail: string
  ignored: string[]
  options: LayoutOption[]
  rounds: LayoutRound[] // empty for suggestions from before the design loop
  max_rounds: number
  used_option: number | null
  used_revision_id: string | null
}

export async function suggestLayouts(variantId: string, changeId: string | null, wish: string): Promise<LayoutSuggestion> {
  return json<LayoutSuggestion>(
    await fetch('/api/v1/layout-suggestions', {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify({ variant_id: variantId, change_id: changeId, wish }),
    }),
  )
}

export const layoutPreviewUrl = (s: LayoutSuggestion, no: number) =>
  `/api/v1/layout-suggestions/${encodeURIComponent(s.id)}/options/${no}.png`
