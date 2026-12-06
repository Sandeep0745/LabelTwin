// Mirrors apps/api/labeltwin_api/routes/ai.py (AODCL, RESEARCH DEMO ONLY).
import { MUTATE, json } from './labels'

export interface AiTask {
  task_id: string
  kind: 'demo' | 'probe' | 'recorded_live'
  title: string
  change_summary: string
}

export interface AiGate {
  name: string
  passed: boolean
  detail: string
}

export interface AiLabCase {
  name: string
  kind: string
  context: Record<string, unknown>
  facts: Record<string, unknown>
  expected: string
  actual: string
  passed: boolean
}

export interface AiCandidateView {
  candidate_row_id: string
  provider_label: string
  research_demo_only: boolean
  task_id: string
  decision: string
  stage: string
  reasons: string[]
  provider: { kind: 'NULL' | 'FIXTURE' | 'LIVE' | 'RECORDED'; name: string; model: string | null }
  retrieved: { document_id: string; start: number; end: number; text: string; score: number }[]
  candidate: {
    action: string
    element_key: string | null
    applicability_dsl: unknown
    rationale: string
    uncertainties: string[]
    retrieved_spans: { document_id: string; start: number; end: number; quoted_text: string }[]
  } | null
  raw_output: string
  gates: AiGate[]
  lab: AiLabCase[]
  diff: Record<string, string[]>
  review: { decision: string | null; reviewer_id: string | null; note: string | null }
  draft_rule_yaml: string | null
}

const enc = encodeURIComponent
export const fetchAiStatus = async () => json<{ mode: string; label: string }>(await fetch('/api/v1/ai/status'))
export const fetchAiTasks = async () => json<AiTask[]>(await fetch('/api/v1/ai/tasks'))
export const runAiTask = async (task_id: string) =>
  json<AiCandidateView>(await fetch('/api/v1/ai/candidates', { method: 'POST', headers: MUTATE, body: JSON.stringify({ task_id }) }))
export const reviewAi = async (row: string, decision: string, note: string) =>
  json<AiCandidateView>(
    await fetch(`/api/v1/ai/candidates/${enc(row)}/review`, { method: 'POST', headers: MUTATE, body: JSON.stringify({ decision, note }) }),
  )
