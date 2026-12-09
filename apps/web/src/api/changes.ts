// Mirrors POST /api/v1/changes/simulate (apps/api/labeltwin_api/routes/changes.py).
export type ClosureClass =
  | 'UNMET'
  | 'ORPHAN_REVIEW'
  | 'VALUE_DRIFT'
  | 'JUSTIFICATION_DRIFT'
  | 'UNKNOWN'
  | 'JUDGMENT_REQUIRED'
  | 'CONFLICT'

export const CLOSURE_ORDER: ClosureClass[] = [
  'UNMET',
  'ORPHAN_REVIEW',
  'VALUE_DRIFT',
  'JUSTIFICATION_DRIFT',
  'UNKNOWN',
  'JUDGMENT_REQUIRED',
  'CONFLICT',
]

export interface Why {
  element_key: string
  rules: string[]
  citations: string[]
  fact_keys: string[]
}

export interface AffectedVariant {
  variant_id: string
  sku: string
  pack_level: string
  market: string
  language: string
  created: string[]
  retired: string[]
  value_changed: string[]
  justification_changed: string[]
  printed_changes?: Record<string, Record<string, [string | null, string | null]>>
  closure_after: Partial<Record<ClosureClass, string[]>>
  new_issues: [ClosureClass, string][]
  pre_existing: [ClosureClass, string][]
  resolved: [ClosureClass, string][]
  why: Why[]
}

export interface MissingWording {
  phrase_key: string
  language: string
  variants: string[]
  needs_english_first: boolean
}

export interface ImpactResponse {
  change_id: string
  change: Record<string, unknown>
  variant_count: number
  affected: AffectedVariant[]
  unaffected_variant_ids: string[]
  requires_human_review: boolean
  impact_hash: string
  elapsed_ms: number
  simulation_only: boolean
  missing_wording: MissingWording[]
  ifu_impact?: IfuImpact[] // FR-82: the approved instructions for use the change reaches
  udi_di_impact?: UdiDiImpact[] // MDR Annex VI Part C 3.9: packs that need a new UDI-DI
  where_used_baseline: {
    flagged: Record<string, string[]>
    variants_missed: string[]
    variants_extra: string[]
    new_elements_not_findable: Record<string, string[]>
  }
}

export interface ApiErrorBody {
  error: { code: string; message: string }
}

export async function simulateChange(
  change: Record<string, unknown>,
  productId: string,
  promptId?: string, // FR-69: the plain sentence this change was proposed for
): Promise<ImpactResponse> {
  const res = await fetch('/api/v1/changes/simulate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-LabelTwin-CSRF': '1' },
    body: JSON.stringify({ product_id: productId, change, effective_at: new Date().toISOString(), dry_run: true, ...(promptId ? { prompt_id: promptId } : {}) }),
  })
  const body: unknown = await res.json()
  if (!res.ok) {
    const err = body as Partial<ApiErrorBody> & { detail?: unknown }
    throw new Error(err.error ? `${err.error.code}: ${err.error.message}` : JSON.stringify(err.detail ?? body))
  }
  return body as ImpactResponse
}

export async function fetchImpact(changeId: string): Promise<ImpactResponse> {
  const res = await fetch(`/api/v1/changes/${encodeURIComponent(changeId)}/impact`)
  if (!res.ok) throw new Error(`Impact of the change returned HTTP ${res.status}`)
  return (await res.json()) as ImpactResponse
}

export interface FactOut {
  key: string
  value: unknown
}

export interface ProposedRule {
  rule_file: string
  usable: boolean
  rule?: string
  title?: string
  citation?: string
  jurisdiction?: string
  basis?: string
  content_hash?: string
  reviewer_kind?: string
  change?: Record<string, unknown>
  problem?: string
}

// ADR-038: every reviewed EU rule that rests on the regulation, as one change. Null when fewer than
// two are available (one rule has its own button).
export function completeEuChange(rules: ProposedRule[]): Record<string, unknown> | null {
  const eu = rules.filter((r) => r.usable && r.jurisdiction === 'EU' && r.basis === 'regulation')
  if (eu.length < 2) return null
  return { type: 'rules_add', rules: eu.map(({ rule_file, content_hash }) => ({ rule_file, content_hash })) }
}

// ADR-023: reviewed rules that enter only through a rule_add change (e.g. the AI-originated BL-01).
export async function fetchProposedRules(): Promise<ProposedRule[]> {
  const r = await fetch('/api/v1/rules/proposed')
  if (!r.ok) throw new Error(`proposed rules: HTTP ${r.status}`)
  return (await r.json()) as ProposedRule[]
}

export async function fetchProducts(): Promise<{id: string; family: string}[]> {
  const res = await fetch('/api/v1/products')
  if (!res.ok) throw new Error(`Product catalog returned HTTP ${res.status}`)
  return res.json()
}

export async function fetchFactKeys(productId: string): Promise<Record<string, FactOut[]>> {
  const res = await fetch(`/api/v1/products/${encodeURIComponent(productId)}/snapshots`)
  if (!res.ok) throw new Error(`Snapshot catalog returned HTTP ${res.status}`)
  const snaps = await res.json() as { sku_id: string; revision: string; facts: FactOut[] }[]
  return Object.fromEntries(snaps.filter(s => s.revision === 'C').map(s => [s.sku_id, s.facts]))
}

export interface UdiDiImpact {
  sku: string
  pack_level: string
  status: 'NEW_UDI_DI_REQUIRED' | 'NEW_UDI_DI_ASSIGNED' | 'UNKNOWN'
  elements: string[] // the 3.9 elements involved, e.g. "(d) packaged sterile"
  gtin_before: string | null
  gtin_after: string | null
}

export interface IfuImpact {
  document: string // MARKET-language
  skus: string[]
  created: string[]
  retired: string[]
  value_changed: string[]
  closure_before: Record<string, string[]>
  closure_after: Record<string, string[]>
  new_issues: [string, string][]
}
