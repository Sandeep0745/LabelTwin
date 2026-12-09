// Plain words for the release path: states, steps, gate conditions and ledger events.
import type { Gate, LedgerEntry, Signature } from '../api/governance'
import { moment } from './source-text'

/** Signature times come without a zone; they are UTC. */
export const when = (iso: string) => moment(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
const human = (code: string) => {
  const t = code.toLowerCase().replaceAll('_', ' ')
  return t.charAt(0).toUpperCase() + t.slice(1)
}

const STATUS: Record<string, string | undefined> = {
  AUTHORING: 'Drafted, not checked yet',
  VALIDATING: 'Being checked',
  PENDING_RA: 'Waiting for the RA signature',
  PENDING_QA: 'Waiting for the QA signature',
  APPROVED: 'Signed twice, ready to release',
  RELEASED: 'Released',
  SUPERSEDED: 'Replaced by a newer label',
  NEEDS_CORRECTION: 'Needs correction',
  REJECTED: 'Rejected',
  ABSTAINED: 'Closed without a decision',
}
export const statusText = (s: string) => STATUS[s] ?? human(s)
export const DECISION: Record<string, string> = { APPROVE: 'Approve', NEEDS_CORRECTION: 'Needs correction', REJECT: 'Reject', ABSTAIN: 'Abstain' }

const DONE: Record<string, number | undefined> = { PENDING_RA: 2, PENDING_QA: 3, APPROVED: 4, RELEASED: 5, SUPERSEDED: 5 }
/** How many of the five steps are finished in this state. */
export const stepsDone = (status: string) => DONE[status] ?? 1

export interface Step { todo: string; done: string; who: string | null; at: string | null }
export function steps(events: LedgerEntry[], signed: Record<'RA' | 'QA', Signature | undefined>): Step[] {
  const of = (todo: string, done: string, type: string): Step => {
    const e = events.findLast((x) => x.event_type === type)
    return { todo, done, who: e?.actor_id ?? null, at: e?.created_at ?? null }
  }
  const sig = (role: string, s: Signature | undefined): Step => ({ todo: `${role} signs`, done: `${role} signed`, who: s?.actor_id ?? null, at: s?.signed_at_utc ?? null })
  return [of('Draft', 'Drafted', 'REVISION_DRAFTED'), of('Check', 'Checked', 'VERIFICATION_RESULT'), sig('RA', signed.RA), sig('QA', signed.QA), of('Release', 'Released', 'RELEASED')]
}

export interface Condition { title: string; ok: boolean; reasons: { code: string; message: string }[] }
const UNCHANGED = new Set(['NOT_VERIFIED', 'STALE_ARTIFACT', 'STALE_RULESET', 'STALE_FACTS', 'STALE_PHRASES', 'IMPACT_CHANGED'])
const CONTENT = new Set(['BLOCKING_FINDINGS', 'UNRESOLVED_UNKNOWN_OR_CONFLICT', 'UNAPPROVED_PHRASE', 'UNMET_OBLIGATION', 'VALUE_DRIFT', 'ORPHAN_NOT_EXCEPTED', 'JUSTIFICATION_DRIFT_UNREVIEWED', 'COVERAGE_INCOMPLETE'])
const bySigner = (role: 'RA' | 'QA') => (code: string) => code.startsWith(`${role}_`) || code.includes(`_${role}_`) || (role === 'RA' && code === 'JUDGMENT_NOT_REVIEWED')

/** The server's reasons, sorted under the question each one answers. No reason is left out. */
export function conditions(gate: Gate): Condition[] {
  const left = [...gate.reasons]
  const take = (title: string, test: (code: string) => boolean): Condition => {
    const reasons = left.filter((r) => test(r.code))
    for (const r of reasons) left.splice(left.indexOf(r), 1)
    return { title, ok: reasons.length === 0, reasons }
  }
  const unchanged = take('Checked, and nothing has changed since', (c) => UNCHANGED.has(c))
  const content = take('The selected content checks have no open problem', (c) => CONTENT.has(c))
  if (unchanged.reasons.some((r) => r.code === 'NOT_VERIFIED') && content.ok) content.ok = false // not looked at yet
  const ra = take('RA signed this file', bySigner('RA'))
  const qa = take('QA signed this file', bySigner('QA'))
  const rest = take('The label is at the release step', () => true)
  const packs = (gate.release_set ?? []).map((m) => ({
    code: m.variant_id,
    message: `${m.variant_id}: ${m.ready ? 'ready' : m.revision_id ? 'not ready, verify and sign it before releasing' : 'not drafted yet, draft it for this change'}`,
  }))
  return [
    unchanged, content, ra, qa, rest,
    ...(packs.length ? [{ title: 'Other packs of this product, released together', ok: (gate.release_set ?? []).every((m) => m.ready), reasons: packs }] : []),
  ]
}

const EVENT: Record<string, string | undefined> = {
  CHANGE_SIMULATED: 'Impact calculated', CHANGE_COMMITTED: 'Change confirmed', ECO_OPENED: 'Change order opened',
  AUTHORING_STARTED: 'Drafting started', REVISION_DRAFTED: 'Label drafted', VERIFICATION_RUN: 'Check started',
  VERIFICATION_RESULT: 'Check finished', SIGNATURE_FAILED: 'Signature refused', RELEASED: 'Label released',
  RELEASE_REFUSED: 'Release refused', CHANGE_RELEASED: 'Whole change released', ECO_CLOSED: 'Change order closed',
  SUPERSEDED: 'Replaced by a newer label',
}
export const refused = (e: LedgerEntry) => /REFUSED|FAILED/.test(e.event_type)
export function eventText(e: LedgerEntry): string {
  if (e.event_type === 'SIGNATURE') {
    const decision = String(e.payload.decision)
    return `${String(e.payload.role)} signed: ${DECISION[decision] ?? decision}`
  }
  return EVENT[e.event_type] ?? human(e.event_type)
}
