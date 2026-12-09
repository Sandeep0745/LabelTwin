// Mirrors apps/api/labeltwin_api/routes/governance.py and the Phase 4 routes in labels.py.
import { MUTATE, json } from './labels'

export interface Me {
  user_id: string
  display_name: string
  role: 'ENGINEER' | 'RA' | 'QA' | 'AUDITOR' | 'OPERATOR'
}

export interface GateReason {
  code: string
  message: string
}

export interface Gate {
  revision_id: string
  state: string
  allowed: boolean
  reasons: GateReason[]
  wording: string
  /** ADR-037: other pack levels of the same SKU/market/language from this change, released together */
  release_set?: { revision_id: string | null; variant_id: string; state: string; ready: boolean }[]
}

export interface Signature {
  approval_id: string
  actor_id: string
  display_name: string | null
  role: string
  decision: string
  meaning: string
  reason: string
  signed_at_utc: string | null
  artifact_hash: string
  ruleset_hash: string
  facts_hash: string
  phrase_hash: string
  control: string
}

export interface LedgerEntry {
  seq: number
  entity_ref: string
  actor_id: string | null
  event_type: string
  payload: Record<string, unknown>
  created_at: string
  event_hash: string
}

export interface ChainCheck {
  ok: boolean
  events_checked: number
  first_bad_seq: number | null
  problem: string | null
  limitation: string
}

export interface Trace {
  element: { key: string; kind: string; printed_text: string; phrase: { key: string; status: string } | null }
  obligation: { element_key: string; element_type: string; required_value: unknown; severity: string } | null
  rules: {
    rule: string
    citation: string
    title: string | null
    source: { document_id: string; url: string | null; exact_clause: string | null; verified: boolean; verified_by: string | null } | null
    review: { approved_by: string | null; reviewer_kind: string } | null
  }[]
  facts: { key: string; value: unknown }[]
  approvals: Signature[]
  eco: { eco_id: string; status: string; expected_impact_hash: string } | null
  non_obligation_exception: string | null
  missing_links: string[]
}

export interface InjectResult {
  sandbox_revision_id: string
  fault: string
  verdict: string
  blocking: { check_id: string; element_key: string | null; message: string }[]
  gate: { allowed: boolean; reasons: GateReason[] }
  note: string
}

export const FAULTS = [
  'CORRUPT_GTIN',
  'WRONG_DI',
  'DROP_PI',
  'PLAIN_DATAMATRIX',
  'REMOVE_PHRASE',
  'SWAP_FILE',
  'UNKNOWN_FACT',
  'CONFLICT_FACT',
  'WRONG_SYMBOL_IMAGE',
] as const

const post = (url: string, body?: unknown, extra: Record<string, string> = {}) =>
  fetch(url, { method: 'POST', headers: { ...MUTATE, ...extra }, body: body === undefined ? undefined : JSON.stringify(body) })
// Sign, release and commit need a fresh Idempotency-Key per user action (ADR-019); a retry of the
// same action would reuse it, so the server returns the stored result instead of acting twice.
const once = (url: string, body?: unknown) => post(url, body, { 'Idempotency-Key': crypto.randomUUID() })
const enc = encodeURIComponent

export const fetchMe = async () => json<Me | null>(await fetch('/api/v1/auth/me'))
export const login = async (user_id: string, password: string) => json<Me>(await post('/api/v1/auth/login', { user_id, password }))
export const logout = async () => json<{ signed_out: boolean }>(await post('/api/v1/auth/logout'))

export const commitChange = async (changeId: string) =>
  json<{ change_id: string; status: string; eco_id: string }>(await once(`/api/v1/changes/${enc(changeId)}/commit`))
export const fetchGate = async (rev: string) => json<Gate>(await fetch(`/api/v1/labels/${enc(rev)}/gate`))
export const fetchApprovals = async (rev: string) => json<Signature[]>(await fetch(`/api/v1/approvals/${enc(rev)}`))
export const fetchTrace = async (rev: string, key: string) => json<Trace>(await fetch(`/api/v1/labels/${enc(rev)}/trace/${enc(key)}`))
export const fetchAudit = async (rev: string) => json<{ events: LedgerEntry[] }>(await fetch(`/api/v1/audit/${enc(rev)}`))
export const verifyChain = async () => json<ChainCheck>(await fetch('/api/v1/audit/verify-chain'))
export const evidenceUrl = (rev: string) => `/api/v1/evidence/${enc(rev)}/download`
// FR-81: released artwork with trim and bleed boxes, crop marks and a slug, after preflight
export const printReadyUrl = (rev: string) => `/api/v1/labels/${enc(rev)}/print-ready.pdf`

export async function decide(
  rev: string,
  body: { decision: string; reason: string; password: string; artifact_hash: string },
) {
  return json<{ status: string; signature: Signature }>(await once(`/api/v1/approvals/${enc(rev)}/decision`, body))
}

export const releaseLabel = async (rev: string) => json<{ status: string; change_released: boolean; released_with?: string[] }>(await once(`/api/v1/labels/${enc(rev)}/release`))

export const injectFault = async (revision_id: string, fault: string, value: string | null) =>
  json<InjectResult>(await post('/api/v1/sandbox/inject', { revision_id, fault, value: value || null }))
