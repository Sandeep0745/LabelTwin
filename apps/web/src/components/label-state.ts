// What the label map shows for one label variant, taken from its newest open or released revision.
import type { LabelSummary, Variant } from '../api/labels'

export type LabelState = 'affected' | 'released' | 'waiting' | 'drafting' | 'blocked' | 'baseline'

export const STATE: Record<LabelState, { text: string; color: string; icon: string }> = {
  affected: { text: 'Must change', color: 'var(--color-accent)', icon: 'M8 3.6 13 12H3z' }, // only inside an agent run
  released: { text: 'Released', color: 'var(--color-st-released)', icon: 'm4 8.5 2.8 2.8L12 5.5' },
  waiting: { text: 'Waiting for a person', color: 'var(--color-st-waiting)', icon: 'M8 4.2V8l2.6 1.8' },
  drafting: { text: 'In drafting', color: 'var(--color-st-drafting)', icon: 'M4.5 11.5 5 9l5.5-5.5 2 2L7 11z' },
  blocked: { text: 'Needs correction', color: 'var(--color-st-blocked)', icon: 'M8 3.8v5M8 11.2v1' },
  baseline: { text: 'Approved baseline, no new artwork', color: 'var(--color-slate-300)', icon: 'M6.5 8h3' },
}
export const STATE_ORDER: LabelState[] = ['affected', 'released', 'waiting', 'drafting', 'blocked', 'baseline']

const CLOSED = new Set(['SUPERSEDED', 'REJECTED', 'ABSTAINED'])
const BY_STATUS: Record<string, LabelState | undefined> = {
  RELEASED: 'released',
  PENDING_RA: 'waiting',
  PENDING_QA: 'waiting',
  APPROVED: 'waiting', // signed, but a person still has to release it
  NEEDS_CORRECTION: 'blocked',
}

export const stateOf = (status: string): LabelState => BY_STATUS[status] ?? 'drafting'

export interface MapLabel extends Variant {
  state: LabelState
  status: string | null
  revisionId: string | null
}

/** `labels` is newest first, as the API returns it. Sandbox copies from Judge Mode never count. */
export function mapLabels(variants: Variant[], labels: LabelSummary[]): MapLabel[] {
  const newest = new Map<string, LabelSummary>()
  for (const l of labels) if (!l.sandbox && !CLOSED.has(l.status) && !newest.has(l.variant_id)) newest.set(l.variant_id, l)
  return variants.map((v) => {
    const l = newest.get(v.variant_id)
    return {
      ...v,
      state: l ? stateOf(l.status) : 'baseline',
      status: l?.status ?? null,
      revisionId: l?.revision_id ?? null,
    }
  })
}

const PACK: Record<string, string> = { unit: 'Pouch', shelf: 'Shelf box' }
export const LANGUAGE: Record<string, string> = { en: 'English', de: 'German', fr: 'French' }
export const packName = (p: string) => PACK[p] ?? p
export const labelName = (v: Variant) => `${packName(v.pack_level)}, ${v.market}, ${LANGUAGE[v.language] ?? v.language}`
