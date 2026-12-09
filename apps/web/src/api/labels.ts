// Mirrors apps/api/labeltwin_api/routes/labels.py.
export const MUTATE = { 'Content-Type': 'application/json', 'X-LabelTwin-CSRF': '1' }

export interface DraftResult {
  revision_id: string
  variant_id: string
  status: string
  artifact_hash: string | null
  font_size: number | null
  blocked_reason: string | null
}

export interface LabelElement {
  key: string
  kind: string
  value: unknown
  bbox: number[] | null
  justified_by: string[]
  exception: string | null
}

export interface LabelDetail {
  revision_id: string
  variant_id: string
  status: string
  change_request_id: string | null
  artifact_hash: string | null
  ruleset_hash: string | null
  facts_hash: string | null
  phrase_hash: string | null
  template_hash: string | null
  renderer_version: string | null
  font_size: number | null
  blocked_reason: string | null
  layout: {
    columns: string[][]
    first_column_percent: number | null
    barcode: string
    emphasis?: string[] // ADR-051: bold and larger
    bottom?: string[] // ADR-051: at the bottom of their column
  } | null
  elements: LabelElement[]
  latest_validation: { run_id: string; verdict: string; artifact_hash: string } | null
}

export interface Finding {
  check_id: string
  element_key: string | null
  severity: 'blocking' | 'review' | 'info'
  message: string
  expected: unknown
  actual: unknown
}

export interface Verification {
  revision_id: string
  verdict: 'BLOCKED' | 'REVIEW_REQUIRED' | 'SELECTED_CHECKS_PASSED'
  counts?: { blocking: number; review: number; info: number }
  findings: Finding[]
  decoded: {
    symbology_identifier: string
    is_gs1: boolean
    elements: Record<string, string> | null
    decoder_hri: string
    parse_error: string | null
  } | null
}

export interface Variant {
  variant_id: string
  sku: string
  pack_level: string
  market: string
  language: string
}

export interface LabelSummary {
  revision_id: string
  variant_id: string
  status: string
  change_request_id: string | null
  sandbox: boolean
}

export async function json<T>(res: Response): Promise<T> {
  const body: unknown = await res.json()
  if (!res.ok) {
    const e = body as {
      error?: { code: string; message: string; details?: { reasons?: { code: string }[] } }
      detail?: unknown
    }
    const reasons = e.error?.details?.reasons?.map((r) => r.code).join(', ')
    throw new Error(
      e.error
        ? `${e.error.code}: ${e.error.message}${reasons ? ` (${reasons})` : ''}`
        : JSON.stringify(e.detail ?? body),
    )
  }
  return body as T
}

export const fetchVariants = async () => json<Variant[]>(await fetch('/api/v1/variants'))
export const fetchLabels = async (limit = 100) => json<LabelSummary[]>(await fetch(`/api/v1/labels?limit=${limit}`))
export const fetchLabel = async (rev: string) =>
  json<LabelDetail>(await fetch(`/api/v1/labels/${encodeURIComponent(rev)}`))
export const fetchFindings = async (rev: string) =>
  json<Verification>(await fetch(`/api/v1/labels/${encodeURIComponent(rev)}/findings`))

export async function draftLabel(
  variantId: string,
  changeId: string | null,
  promptId: string | null = null,
  layout: { suggestionId: string; option: number } | null = null,
): Promise<DraftResult> {
  const body: Record<string, string | number | null> = { variant_id: variantId, change_id: changeId || null }
  if (promptId) body.prompt_id = promptId // FR-66: drafted from a plain-language request
  if (layout) {
    body.layout_suggestion_id = layout.suggestionId // FR-67: the layout the person picked
    body.layout_option = layout.option
  }
  return json<DraftResult>(
    await fetch('/api/v1/labels/draft', { method: 'POST', headers: MUTATE, body: JSON.stringify(body) }),
  )
}

export async function draftForChange(changeId: string): Promise<{ revisions: DraftResult[] }> {
  return json(await fetch(`/api/v1/changes/${encodeURIComponent(changeId)}/draft-labels`, { method: 'POST', headers: MUTATE }))
}

export async function verifyLabel(rev: string): Promise<Verification> {
  return json<Verification>(await fetch(`/api/v1/labels/${encodeURIComponent(rev)}/verify`, { method: 'POST', headers: MUTATE }))
}

export const artworkUrl = (rev: string, format: 'png' | 'pdf' = 'png') =>
  `/api/v1/labels/${encodeURIComponent(rev)}/artwork?format=${format}`
export const redlineUrl = (rev: string) => `/api/v1/labels/${encodeURIComponent(rev)}/redline.png`

/** Printed values that differ from the label this draft replaces: element -> field -> [before, after]. */
export type Printed = Record<string, Record<string, [string | null, string | null]>>
export async function fetchPrinted(rev: string): Promise<Printed> {
  const r = await fetch(`/api/v1/labels/${encodeURIComponent(rev)}/redline`)
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return ((await r.json()) as { printed?: Printed }).printed ?? {}
}

export function hashParam(name: string): string | null {
  return new URLSearchParams(window.location.hash.split('?')[1] ?? '').get(name)
}
