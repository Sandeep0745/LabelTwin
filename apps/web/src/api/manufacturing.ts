// Mirrors apps/api/labeltwin_api/routes/manufacturing.py (ADR-025). SIMULATED line-side check:
// a demonstration, never line clearance.
import { MUTATE, json } from './labels'

export interface WorkOrder {
  work_order_id: string
  variant_id: string
  sku: string
  pack_level: string
  market: string
  language: string
  lot: string
  effective_date: string
  gtin: string
  expected_revision_id: string
  expected_revision: string
  artifact_hash: string
  simulated: boolean
  contents?: { sku: string; unit_gtin: string; carton_gtin: string; units_per_carton: number; lot: string; expiry_ai17?: string | null; french_size?: number | null }
  notice?: string
}

export interface WorkOrderEvent {
  seq: number
  event_type: string
  actor_id: string | null
  created_at: string
  payload: Record<string, unknown>
}

export interface ScanResult {
  work_order_id: string
  outcome: 'ACCEPT' | 'REVIEW_REQUIRED' | 'HOLD'
  reasons: { code: string; message: string; severity: 'blocking' | 'review' }[]
  artwork: { status: 'MATCH' | 'UNCONFIRMED' | 'MISMATCH'; diff_fraction: number | null; note: string } | null
  decoded: {
    product: Record<string, string> | null
    product_error: string | null
    revision_code: { revision_id: string; hash_prefix: string; work_order_id: string } | null
    other_codes: string[]
  }
  expected: { gtin: string; lot: string; revision_id: string; current_revision_id: string | null }
  notice: string
}

export interface NewWorkOrder {
  sku: string
  pack_level: string
  market: string
  language: string
  lot: string
  effective_date: string
}

export const fetchWorkOrders = async () => json<WorkOrder[]>(await fetch('/api/v1/work-orders'))
export const fetchWorkOrder = async (id: string) =>
  json<WorkOrder & { events: WorkOrderEvent[] }>(await fetch(`/api/v1/work-orders/${encodeURIComponent(id)}`))
export const createWorkOrder = async (body: NewWorkOrder) =>
  json<WorkOrder>(await fetch('/api/v1/work-orders', { method: 'POST', headers: MUTATE, body: JSON.stringify(body) }))
export const printJobUrl = (id: string) => `/api/v1/work-orders/${encodeURIComponent(id)}/print-job.pdf`

async function encodeScan(file: File) {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  const kind = file.name.toLowerCase().endsWith('.png') ? 'png' : 'pdf'
  return { file_b64: btoa(binary), kind }
}

export async function scanPack(id: string, file: File): Promise<ScanResult> {
  return json<ScanResult>(
    await fetch(`/api/v1/work-orders/${encodeURIComponent(id)}/scan`, {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify(await encodeScan(file)),
    }),
  )
}

export interface PairResult {
  outcome: 'HOLD' | 'ACCEPT'
  reasons: string[]
  decoded: { pouch: {product: Record<string, string> | null; gauge_fr?: number | null}; carton: {product: Record<string, string> | null}; mock_product?: {sku: string | null} }
  scope: string
}

export async function scanPair(id: string, pouch: File, carton: File, source: string, token?: File) {
  const endpoint = token ? 'identity-scan' : 'pair-scan'
  const body = { mock_product: token ? await encodeScan(token) : undefined, pouch: await encodeScan(pouch), carton: await encodeScan(carton), capture_source: source }
  return json<PairResult>(await fetch(`/api/v1/work-orders/${encodeURIComponent(id)}/${endpoint}`, {
    method: 'POST', headers: MUTATE, body: JSON.stringify(body),
  }))
}
