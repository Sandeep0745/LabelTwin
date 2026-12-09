// Mirrors apps/api/labeltwin_api/routes/agent_runs.py (FR-76, ADR-045). The program fixes the order
// of the steps; a person decides at every stop, and nothing here can sign or release.
import type { ChangePrompt } from './changePrompts'
import { MUTATE, json } from './labels'
import type { LayoutSuggestion } from './layouts'

export type AgentName = 'impact' | 'writer' | 'designer' | 'checker' | 'audit'
export type AgentStage =
  | 'WAITING_WORDING'
  | 'WAITING_CONFIRM'
  | 'WAITING_LAYOUT'
  | 'WAITING_SIGNATURES'
  | 'STOPPED'

export interface AgentStep {
  agent: AgentName
  by: string
  result: 'PASSED' | 'WAITING' | 'STOPPED'
  summary: string
  input: string[]
  output: string[]
  at: string
}

export interface AgentRun {
  id: string
  request: string
  wish: string
  stage: AgentStage
  steps: AgentStep[]
  not_started: AgentName[]
  change_id: string | null
  change: ChangePrompt | null
  layout: LayoutSuggestion | null
  labels: { revision_id: string; variant_id: string; status: string; signed_by: string[] }[]
  created_by: string
  created_at: string
  notice: string
}

export interface AgentRunRow {
  id: string
  request: string
  stage: AgentStage
  change_id: string | null
}

const BASE = '/api/v1/agent-runs'
/** localStorage key of the run the Agent Run screen opens with. */
export const LAST_RUN = 'lastAgentRunId'

export const fetchRuns = async () => json<{ runs: AgentRunRow[]; notice: string }>(await fetch(BASE))

export const fetchRun = async (id: string) => json<AgentRun>(await fetch(`${BASE}/${encodeURIComponent(id)}`))

export const startRun = async (text: string, wish: string) =>
  json<AgentRun>(await fetch(BASE, { method: 'POST', headers: MUTATE, body: JSON.stringify({ text, wish }) }))

export const continueRun = async (run: AgentRun, option?: number) =>
  json<AgentRun>(
    await fetch(`${BASE}/${encodeURIComponent(run.id)}/continue`, {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify({ stage: run.stage, option: option ?? null }),
    }),
  )
