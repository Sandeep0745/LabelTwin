// Mirrors apps/api/labeltwin_api/routes/benchmarks.py (read-only; FR-75 Benchmark Dashboard).
import { json } from './labels'

export type RunKind = 'PRE_REGISTERED' | 'REPRODUCIBILITY_RERUN' | 'POST_HOC' | 'LATER_RUN' | 'DEV_SELF_TEST' | 'OTHER'

export interface RunHeader {
  run_id: string
  kind: RunKind
  kind_label: string
  split: 'dev' | 'heldout'
  seed: number
  commit: string
  dirty: boolean
  started_utc: string | null
  tag: string | null
}

/** {x, n} with a Wilson 95% interval (independent items), as the harness writes it. */
export interface Rate {
  x: number
  n: number
  rate: number | null
  ci95: [number, number] | null
  upper_bound_3_over_n?: number
}

/** Cluster-aware interval (POST-HOC runs): null ci95 when too few clusters. */
export interface ClusterRate {
  x: number
  n: number
  clusters: number
  ci95: [number, number] | null
  method: string | null
  note?: string
}

export interface RunDetail extends RunHeader {
  manifest: { files: number; verified: boolean; mismatched: string[]; unlisted: string[] }
  summary: {
    T1: Record<string, unknown>
    T2?: Record<string, unknown> & { ablations?: Record<string, Record<string, Rate>> }
    T4?: { passed: number; tests: number; note?: string }
    T5?: Record<string, Rate>
  } | null
  cluster_ci: { note: string; T1: Record<string, ClusterRate>; T2?: Record<string, ClusterRate> } | null
}

export const fetchRuns = async () => json<RunHeader[]>(await fetch('/api/v1/benchmarks'))
export const fetchRun = async (id: string) =>
  json<RunDetail>(await fetch(`/api/v1/benchmarks/${encodeURIComponent(id)}`))
