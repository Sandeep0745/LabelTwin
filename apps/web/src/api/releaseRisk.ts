// Mirrors apps/api/labeltwin_api/routes/release_risk.py (FR-49, ADR-033). Rule-based triage order
// of label variants before release: not machine learning, not a probability, never a gate.
import { json } from './labels'

export type Band = 'LOW' | 'MEDIUM' | 'HIGH'

export interface RiskSignal {
  code: string
  label: string
  count: number
  points: number
  capped: boolean
  items: string[]
}

export interface VariantRisk {
  variant_id: string
  rank: number
  score: number
  band: Band
  signals: RiskSignal[]
  product_id: string
  sku: string
  pack_level: string
  market: string
  language: string
  label_in_effect: string
  latest_revision: { id: string; revision: string; status: string; verdict: string | null } | null
}

export interface SkuRisk {
  sku: string
  product_id: string
  max_score: number
  band: Band
  variants: number
  high?: number
  medium?: number
  low?: number
}

export interface RiskPolicy {
  provenance: string
  reviewer_kind: string
  written_by: string
  version: string
  recent_rule_days: number
  bands: { high: number; medium: number }
  signals: Record<string, { points: number; cap: number; label: string }>
}

export interface ReleaseRiskReport {
  as_of: string
  products: string[]
  variants: VariantRisk[]
  skus: SkuRisk[]
  policy: RiskPolicy
  inputs: {
    source_rechecks: {
      source_id: string
      created_at: string
      verdict: string
      compared_provenance: string
      rules_to_review: string[]
    }[]
  }
  notice: string
}

export async function fetchReleaseRisk(product?: string): Promise<ReleaseRiskReport> {
  const q = product ? `?${new URLSearchParams({ product }).toString()}` : ''
  return json<ReleaseRiskReport>(await fetch(`/api/v1/release-risk${q}`))
}
