// Mirrors apps/api/labeltwin_api/routes/live_scan.py. Reads only: no scan is recorded.
import { json } from './labels'

export type SeenState = 'OK' | 'DIFFERENT' | 'UNCLEAR'
export type Quad = [number, number][]

export interface ScanTarget {
  revision_id: string
  variant_id: string
  status: string
  codes: Record<string, string>
  elements: { key: string; kind: string; text: string }[]
  tests: { id: string; title: string }[]
  notice: string
}

export interface FrameResult {
  step: 'SEARCHING' | 'ALIGNING' | 'OTHER_LABEL' | 'CHECKED'
  frame: [number, number]
  codes: Record<string, string> | null
  code_differences: { ai: string; expected: string | null; seen: string | null }[]
  other_product: string | null
  outline: Quad
  elements: { key: string; state: SeenState; quad: Quad }[]
  quality: number
}

const url = (rev: string, rest = '') => `/api/v1/live-scan/${encodeURIComponent(rev)}${rest}`

export const fetchTarget = async (rev: string) => json<ScanTarget>(await fetch(url(rev)))
export const testPhotoUrl = (rev: string, id: string) => url(rev, `/test-photo/${encodeURIComponent(id)}`)
export const testSheetUrl = (rev: string) => url(rev, '/test-sheet.pdf')
export const checkFrame = async (rev: string, frame: Blob, signal?: AbortSignal) =>
  json<FrameResult>(
    await fetch(url(rev, '/frame'), { method: 'POST', headers: { 'Content-Type': 'image/jpeg', 'X-LabelTwin-CSRF': '1' }, body: frame, signal }),
  )
