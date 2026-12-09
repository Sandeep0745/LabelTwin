// Plain names for the saved law texts and their versions.
import type { SnapshotSummary, SourceEntry, WatchState } from '../api/sources'

const NAMES: Record<string, string | undefined> = {
  'ecfr-21-801': 'US labeling rules (21 CFR 801)',
  'ecfr-21-801-18': 'US date format (21 CFR 801.18)',
  'eu-mdr-2017-745': 'EU medical device regulation (MDR)',
  'fda-mr-guidance-2023': 'FDA guidance on MRI safety',
}
export const sourceName = (source: string, fallback = source) => NAMES[source] ?? fallback
export const day = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
export const moment = (iso: string) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

export type Mark = 'used' | 'same' | 'changed' | 'reviewed' | 'unknown'
export interface Point {
  source: string
  version: string | null // null: the text our rules use
  at: string // when it was saved here
  mark: Mark
  simulated: boolean
  text: string
}

/** Everything known about one saved version, from the last automatic check and the alerts. */
export function pointsOf(s: SourceEntry, w: WatchState): Point[] {
  const compared = w.last_check?.results.find((r) => r.source === s.source)?.compared ?? []
  const mark = (v: SnapshotSummary): Mark => {
    if (w.alerts.some((a) => a.source === s.source && a.version === v.name)) {
      return w.alerts.some((a) => a.source === s.source && a.version === v.name && a.acknowledged_at === null) ? 'changed' : 'reviewed'
    }
    const verdict = compared.find((c) => c.version === v.name)?.verdict
    return verdict === 'NO_CITED_CHANGE' ? 'same' : verdict ? 'changed' : 'unknown'
  }
  return [
    { source: s.source, version: null, at: s.retrieved_at, mark: 'used', simulated: s.provenance === 'SIMULATED', text: `The text our rules use, saved ${day(s.retrieved_at)}` },
    ...s.versions.map((v): Point => {
      const m = mark(v)
      const what = { used: '', same: 'no cited clause changed', changed: 'a cited clause changed, to review', reviewed: 'a cited clause changed, reviewed', unknown: 'not compared yet' }[m]
      const simulated = v.provenance === 'SIMULATED'
      return { source: s.source, version: v.name, at: v.retrieved_at, mark: m, simulated, text: `${simulated ? 'Simulated text, not law' : 'Newer official text'}, saved ${day(v.retrieved_at)}: ${what}` }
    }),
  ]
}
