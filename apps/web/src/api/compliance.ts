// Mirrors apps/api/labeltwin_api/routes/compliance.py (FR-45, ADR-029; pictures: FR-79, ADR-049). Advisory upload check:
// selected checks only, never a compliance determination; it cannot sign, approve or release.
import { MUTATE, json, type LabelSummary } from './labels'

export type ElementStatus = 'FOUND' | 'MISSING' | 'MISMATCH' | 'NOT_APPROVED' | 'UNKNOWN'
export type Severity = 'blocking' | 'review' | 'info'
export type FileKind = 'pdf' | 'picture'

export interface CheckedElement {
  element_key: string
  kind: string
  status: ElementStatus
  severity: Severity
  expected: unknown
  actual: unknown
  rules: { rule: string; citation: string }[]
}

export interface CheckFinding {
  check_id: string
  element_key: string | null
  severity: Severity
  message: string
  expected: unknown
  actual: unknown
}

export interface UploadCheckResult {
  variant_id: string
  change_id: string | null
  requirements_as_of: string
  context: { sku: string; pack_level: string; market: string; language: string }
  file_sha256: string
  verdict: 'BLOCKED' | 'REVIEW_REQUIRED' | 'SELECTED_CHECKS_PASSED'
  checker_version: string
  pages: number
  text_layer: boolean
  symbol_mode: 'project' | 'outside' | 'unknown'
  production_basis: 'supplied' | 'barcode' | 'none'
  counts: Record<Severity, number>
  elements: CheckedElement[]
  findings: CheckFinding[]
  decoded: { elements: Record<string, string> | null; is_gs1: boolean; printed_hri?: string } | null
  file_kind: FileKind
  page_png_b64: string
  marks: { element_key: string; box: Box }[] // shares of the page; empty if the layout is another one
  notice: string
}

export interface UploadCheckInput {
  variantId: string
  file: File
  changeId?: string
  lot?: string
  expiry?: string // YYYY-MM-DD
}

export async function toBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  }
  return btoa(binary)
}

export async function checkUpload(input: UploadCheckInput): Promise<UploadCheckResult> {
  const body: Record<string, string> = {
    variant_id: input.variantId,
    file_b64: await toBase64(input.file),
  }
  if (input.changeId) body.change_id = input.changeId
  if (input.lot) body.lot = input.lot
  if (input.expiry) body.expiry = input.expiry
  return json<UploadCheckResult>(
    await fetch('/api/v1/compliance/check-upload', {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify(body),
    }),
  )
}

// ---- Artwork comparison (FR-46, ADR-030): descriptive, never an approval ----

export type ChangeCategory = 'text' | 'layout' | 'barcode' | 'graphic'
export type Box = [number, number, number, number]

export interface ArtworkChange {
  category: ChangeCategory
  code: string
  message: string
  approved: string | null
  revised: string | null
  approved_box: Box | null
  revised_box: Box | null
  shift_mm: number | null
  ai: string | null
}

export interface ArtworkComparison {
  approved_sha256: string
  revised_sha256: string
  verdict: 'DIFFERENCES_FOUND' | 'NO_DIFFERENCES_FOUND' | 'INCOMPLETE'
  comparer_version: string
  approved_page_mm: [number, number]
  revised_page_mm: [number, number]
  text_compared: boolean
  layout_compared: boolean
  move_tolerance_mm: number
  counts: Record<ChangeCategory, number>
  changes: ArtworkChange[]
  notes: { code: string; message: string }[]
  approved_source: { kind: 'upload' | 'revision'; revision_id: string | null }
  approved_overlay_png_b64: string
  revised_overlay_png_b64: string
  approved_page_png_b64: string
  revised_page_png_b64: string
  file_kinds: [FileKind, FileKind] // approved, revised
  notice: string
}

export type ApprovedSource = { file: File } | { revisionId: string }

export async function compareArtwork(approved: ApprovedSource, revised: File): Promise<ArtworkComparison> {
  const body: Record<string, string> = { revised_file_b64: await toBase64(revised) }
  if ('file' in approved) body.approved_file_b64 = await toBase64(approved.file)
  else body.approved_revision_id = approved.revisionId
  return json<ArtworkComparison>(
    await fetch('/api/v1/compliance/compare-artwork', {
      method: 'POST',
      headers: MUTATE,
      body: JSON.stringify(body),
    }),
  )
}

// ---- Sample files: made by the API from today's label, with known changes ----

export interface SampleFile {
  id: string
  use: 'check' | 'compare'
  title: string
  what: string
}

const SAMPLES = '/api/v1/compliance/samples'
export const fetchSamples = async (use: SampleFile['use']) => (await json<SampleFile[]>(await fetch(SAMPLES))).filter((s) => s.use === use)

/** `id` "approved" is the unchanged label, the approved side of the comparison samples. */
export async function fetchSample(id: string, variantId: string): Promise<File> {
  const r = await fetch(`${SAMPLES}/${encodeURIComponent(id)}?variant_id=${encodeURIComponent(variantId)}`)
  if (!r.ok) await json(r) // throws the message of the API
  const data = await r.blob()
  const ending = data.type === 'application/pdf' ? 'pdf' : data.type === 'image/png' ? 'png' : 'jpg'
  return new File([data], `sample-${id}.${ending}`, { type: data.type })
}

/** Released (or superseded) LabelTwin artwork that can stand for the approved version. */
export async function fetchReleasedLabels(): Promise<LabelSummary[]> {
  const all = await json<LabelSummary[]>(await fetch('/api/v1/labels?limit=200'))
  return all.filter((l) => !l.sandbox && (l.status === 'RELEASED' || l.status === 'SUPERSEDED'))
}
