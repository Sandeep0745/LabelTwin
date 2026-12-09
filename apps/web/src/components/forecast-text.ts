// Plain words for the forecast. The API sends element keys and closure classes.
import type { ForecastCell } from '../api/forecast'
import { elementName } from './scan-verdict'

const REVIEW: Record<string, string | undefined> = {
  UNMET: 'missing, but not blocking',
  VALUE_DRIFT: 'other content, but not blocking',
  ORPHAN_REVIEW: 'no rule asks for it any more',
  JUSTIFICATION_DRIFT: 'stays the same, for another reason',
  UNKNOWN: 'cannot be decided with the product data',
  JUDGMENT_REQUIRED: 'needs an expert decision',
  CONFLICT: 'rules or source systems disagree',
}
// Rule keys (EU-CE-MARK@1.0) and facts (mri_safety) can stand here too.
const named = (key: string) => (key.includes('@') ? `Rule ${key.split('@')[0] ?? key}` : elementName(key.toUpperCase()))

/** Without the notes in brackets; RADIATION becomes radiation, EO stays. */
export const shortTitle = (t: string) =>
  t.replace(/ \([^)]*\)/g, '').replace(/: ([A-Z]{4,})$/, (_, v: string) => `: ${v.toLowerCase()}`)

export interface Problem { part: string; what: string; fails: boolean }

export const problems = (c: ForecastCell): Problem[] => [
  ...c.missing.map((k) => ({ part: named(k), what: 'missing', fails: true })),
  ...c.outdated.map((k) => ({ part: named(k), what: 'out of date', fails: true })),
  ...c.review.map(([cls, k]) => ({ part: named(k), what: REVIEW[cls] ?? cls, fails: false })),
  ...c.reprint.map((k) => ({ part: named(k), what: 'prints something else', fails: false })),
]

export const summary = (c: ForecastCell | undefined) =>
  c ? problems(c).map((p) => `${p.part} (${p.what})`).join(', ') : 'nothing new'
