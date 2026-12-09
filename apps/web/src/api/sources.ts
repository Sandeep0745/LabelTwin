// Mirrors apps/api/labeltwin_api/routes/sources.py (FR-48, ADR-032). Offline re-check of saved
// regulation text against a newer saved version. Advisory: never changes a rule or a label.
import { MUTATE, json } from './labels'

export interface SnapshotSummary {
  name: string
  source_id: string
  title: string
  provenance: string
  retrieved_at: string
  as_of: string
  note: string | null
  clauses: number
  excerpts_sha256: string
  integrity_ok: boolean
}

export interface SourceEntry extends SnapshotSummary {
  source: string
  cited_clauses: Record<string, { active_rules: string[]; proposed_rules: string[]; in_snapshot: boolean }>
  versions: SnapshotSummary[]
}

export interface SourceList {
  sources: SourceEntry[]
  live_fetch: boolean
  notice: string
}

export interface Segment {
  op: 'same' | 'added' | 'removed'
  text: string
}

export interface ClauseChange {
  clause: string
  status: 'UNCHANGED' | 'FORMAT_ONLY' | 'CHANGED' | 'ADDED' | 'REMOVED'
  cited_by: string[]
  segments: Segment[]
}

export interface RecheckFinding {
  code: string
  severity: 'BLOCK' | 'REVIEW' | 'INFO'
  clause: string | null
  rules: string[]
  detail: string
}

export interface RecheckReport {
  source: string
  source_id: string
  cited: SnapshotSummary
  compared: SnapshotSummary
  verdict: 'NO_CITED_CHANGE' | 'REVIEW_REQUIRED' | 'CANNOT_COMPARE'
  changes: ClauseChange[]
  findings: RecheckFinding[]
  rules_to_review: { rule: string; status: 'ACTIVE' | 'PROPOSED'; clauses: string[] }[]
  affected_labels: { variant_id: string; elements: string[]; rules: string[]; unresolved_rules: string[] }[]
  labels_affected: number
  checker_version: string
  notice: string
}

// FR-77 (ADR-046): the timer in the API runs the same comparison without a click.
export interface SourceAlert {
  id: string
  source: string
  version: string
  provenance: string
  verdict: RecheckReport['verdict']
  clauses: string[]
  rules: string[]
  labels: string[]
  raised_at: string
  acknowledged_by: string | null
  acknowledged_at: string | null
  reason: string | null
}

export interface WatchState {
  on: boolean
  every_minutes: number
  online: boolean
  last_check: {
    at: string
    online: boolean
    results: { source: string; online: string; compared?: { version: string; verdict: RecheckReport['verdict'] }[]; problem?: string }[]
  } | null
  next_check: string | null
  alerts: SourceAlert[]
  open_alerts: number
  notice: string
}

export const fetchWatch = async () => json<WatchState>(await fetch('/api/v1/regulatory-sources/watch'))

export const acknowledgeAlert = async (id: string, reason: string) =>
  json<SourceAlert>(
    await fetch(`/api/v1/regulatory-sources/alerts/${encodeURIComponent(id)}/acknowledge`, {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify({ reason }),
    }),
  )

export const fetchSources = async () => json<SourceList>(await fetch('/api/v1/regulatory-sources'))

export async function runRecheck(source: string, version?: string): Promise<RecheckReport> {
  return json<RecheckReport>(
    await fetch('/api/v1/regulatory-sources/recheck', {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify(version ? { source, version } : { source }),
    }),
  )
}
