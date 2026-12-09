// Mirrors apps/api/labeltwin_api/routes/forecast.py (FR-80, ADR-050). What would happen to the labels
// in effect if a rule or the product changed. Not machine learning, not a probability; read-only.
import type { Variant } from './labels'
import { json } from './labels'

export interface ForecastCell {
  state: 'FAILS' | 'REVIEW'
  missing: string[] // required, but not on the label
  outdated: string[] // on the label, but with other content than required
  review: [string, string][] // [closure class, element, rule or fact]
  reprint: string[]
}
export type Cells = Record<string, ForecastCell | undefined> // a label that stays as it is has no cell

export interface ForecastRow {
  id: string
  kind: 'NEW_RULE' | 'RULE_TEXT' | 'PRODUCT'
  title: string
  rules: string[]
  market: string | null
  citations: string[]
  change: Record<string, unknown> | null // for POST /changes/simulate
  fails: number
  review: number
  same: number
  cells: Cells
  missing_wording: { phrase_key: string; language: string; variants: string[] }[]
}

export interface ForecastReport {
  as_of: string
  product: string
  products: string[]
  labels: Variant[]
  today: Cells
  rows: ForecastRow[]
  skipped: { title: string; reason: string }[]
  notice: string
}

export const fetchForecast = async (product: string) =>
  json<ForecastReport>(await fetch(`/api/v1/forecast?${new URLSearchParams({ product }).toString()}`))

/** A change handed from the forecast to the Impact Workspace, where a person really checks it. */
export const HANDOVER = 'forecastChange'
export interface Handover {
  title: string
  product: string
  change: Record<string, unknown>
}
