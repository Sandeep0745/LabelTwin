// Source re-check of saved regulation text (FR-48, ADR-032; case study approach #5).
// On request, offline: the snapshot the rules cite vs a newer saved version, clause by clause, then
// the rules citing a changed clause and the labels those rules shape today. Advisory: nothing is
// changed; a rule fix goes through a governed change. Not continuous monitoring.
import { useEffect, useState } from 'react'
import {
  fetchSources,
  runRecheck,
  type ClauseChange,
  type RecheckReport,
  type SourceList,
} from '../api/sources'
import { useSession } from '../components/session-context'

type Verdict = RecheckReport['verdict']
const VERDICT_STYLE: Record<Verdict, string> = {
  CANNOT_COMPARE: 'bg-red-100 text-red-800 border-red-300',
  REVIEW_REQUIRED: 'bg-amber-100 text-amber-900 border-amber-300',
  NO_CITED_CHANGE: 'bg-emerald-100 text-emerald-800 border-emerald-300',
}
const VERDICT_TEXT: Record<Verdict, string> = {
  CANNOT_COMPARE: 'Cannot compare: a snapshot is damaged or belongs to another document',
  REVIEW_REQUIRED: 'Review required: a clause that rules cite has changed',
  NO_CITED_CHANGE: 'No change in any cited clause (saved clauses only)',
}
const SEVERITY_STYLE = { BLOCK: 'text-red-700', REVIEW: 'text-amber-700', INFO: 'text-slate-500' }
const STATUS_STYLE: Record<ClauseChange['status'], string> = {
  UNCHANGED: 'text-slate-400',
  FORMAT_ONLY: 'text-slate-500',
  CHANGED: 'text-amber-700 font-semibold',
  ADDED: 'text-sky-700 font-semibold',
  REMOVED: 'text-red-700 font-semibold',
}
const PROVENANCE_STYLE = (p: string) =>
  p === 'SIMULATED' ? 'bg-fuchsia-100 text-fuchsia-800 border-fuchsia-300' : 'bg-slate-100 text-slate-700 border-slate-300'

function Provenance({ value }: { value: string }) {
  return <span className={`rounded border px-1.5 py-0.5 font-mono text-xs ${PROVENANCE_STYLE(value)}`}>{value}</span>
}

// Long unchanged runs are shortened to their ends so the change stays in view; cuts fall between
// words.
function shorten(text: string, keep = 160): string {
  if (text.length <= keep * 2 + 20) return text
  const head = text.slice(0, keep)
  const tail = text.slice(-keep)
  const headCut = head.lastIndexOf(' ')
  const tailCut = tail.indexOf(' ')
  return `${headCut > 0 ? head.slice(0, headCut) : head} … ${tailCut >= 0 ? tail.slice(tailCut + 1) : tail}`
}

function ClauseDiff({ change }: { change: ClauseChange }) {
  return (
    <p className="whitespace-pre-wrap rounded border border-slate-200 bg-slate-50 p-3 font-serif text-sm leading-relaxed">
      {change.segments.map((s, i) =>
        s.op === 'same' ? (
          <span key={i} className="text-slate-600">{shorten(s.text)}</span>
        ) : s.op === 'added' ? (
          <ins key={i} className="bg-emerald-100 text-emerald-900 no-underline">{s.text}</ins>
        ) : (
          <del key={i} className="bg-red-100 text-red-800">{s.text}</del>
        ),
      )}
    </p>
  )
}

export function SourceRecheck() {
  const { me } = useSession()
  const [list, setList] = useState<SourceList>()
  const [source, setSource] = useState('ecfr-21-801')
  const [version, setVersion] = useState('')
  const [report, setReport] = useState<RecheckReport>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!me) return
    fetchSources().then(setList).catch((e: unknown) => setError(String(e)))
  }, [me])

  const entry = list?.sources.find((s) => s.source === source)
  const versions = entry?.versions ?? []

  async function run() {
    if (busy) return
    setBusy(true)
    setError('')
    setReport(undefined)
    try {
      setReport(await runRecheck(source, version || undefined))
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const changed = report?.changes.filter((c) => c.status !== 'UNCHANGED') ?? []
  const unchanged = (report?.changes.length ?? 0) - changed.length

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Source Re-check</h2>
        <p className="text-sm text-slate-500">
          For: anyone signed in · FR-48 · rule-based, advisory, audited. Compares the official text the rules cite
          with a newer saved version, clause by clause, and lists the rules citing a changed clause and the labels
          those rules shape today. On request and offline: not continuous monitoring.
        </p>
      </div>
      {!me && <p className="text-sm text-amber-700">Sign in to run the re-check.</p>}
      {error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {/* 1. Saved sources */}
      <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
        <h3 className="font-semibold text-slate-900">1 · Saved official texts and the rules citing them</h3>
        {list && (
          <table className="w-full text-left text-xs">
            <thead className="text-slate-500">
              <tr><th className="py-1">Source</th><th>Cited snapshot</th><th>Clauses → rules</th><th>Newer saved versions</th></tr>
            </thead>
            <tbody>
              {list.sources.map((s) => (
                <tr key={s.source} className="border-t align-top">
                  <td className="py-2 pr-3">
                    <p className="font-mono">{s.source_id}</p>
                    <p className="text-slate-500">{s.title}</p>
                  </td>
                  <td className="pr-3">
                    <Provenance value={s.provenance} /> <span className="text-slate-500">as of {s.as_of}</span>
                    <p className={s.integrity_ok ? 'text-emerald-700' : 'text-red-700'}>
                      {s.integrity_ok ? 'hash matches' : 'HASH MISMATCH'}
                    </p>
                  </td>
                  <td className="pr-3">
                    {Object.entries(s.cited_clauses)
                      .filter(([, c]) => c.active_rules.length + c.proposed_rules.length > 0)
                      .map(([clause, c]) => (
                        <p key={clause}>
                          <span className="font-mono">{clause}</span> → {c.active_rules.join(', ')}
                          {c.proposed_rules.length > 0 && (
                            <span className="text-slate-500"> (+ proposed {c.proposed_rules.join(', ')})</span>
                          )}
                        </p>
                      ))}
                  </td>
                  <td>
                    {s.versions.length === 0 && <span className="text-slate-400">none saved</span>}
                    {s.versions.map((v) => (
                      <p key={v.name}><Provenance value={v.provenance} /> <span className="font-mono">{v.name}</span></p>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {list && !list.live_fetch && (
          <p className="text-xs text-slate-500">
            This screen never fetches: it compares saved versions only. A live version from eCFR or the EU Publications Office is saved on request by scripts/fetch_sources.py (PUBLIC_FETCHED, not reviewed) and never replaces the cited snapshot.
          </p>
        )}
      </div>

      {/* 2. Run */}
      <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
        <h3 className="font-semibold text-slate-900">2 · Re-check one source</h3>
        <fieldset disabled={!me || busy} className="flex flex-wrap items-end gap-3">
          <label className="grid gap-1">
            Source
            <select className="rounded border px-2 py-1" value={source} onChange={(e) => { setSource(e.target.value); setVersion(''); setReport(undefined) }}>
              {(list?.sources ?? []).map((s) => <option key={s.source} value={s.source}>{s.source_id}</option>)}
            </select>
          </label>
          <label className="grid gap-1">
            Compare with
            <select className="rounded border px-2 py-1" value={version} onChange={(e) => { setVersion(e.target.value); setReport(undefined) }}>
              <option value="">Newest saved version</option>
              {versions.map((v) => <option key={v.name} value={v.name}>{v.name} ({v.provenance})</option>)}
            </select>
          </label>
          <button type="button" disabled={versions.length === 0} onClick={() => void run()} className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50">
            {busy ? 'Re-checking…' : 'Re-check'}
          </button>
        </fieldset>
        {entry && versions.length === 0 && (
          <p className="text-xs text-slate-500">No newer saved version of {entry.source_id}: there is nothing to compare yet.</p>
        )}
      </div>

      {report && (
        <div className="space-y-4">
          <div className={`rounded border p-3 text-sm ${VERDICT_STYLE[report.verdict]}`}>
            <p className="font-semibold">{VERDICT_TEXT[report.verdict]}</p>
            <p>
              {changed.length} clause(s) differ · {unchanged} unchanged · {report.rules_to_review.length} rule(s) to
              re-review · {report.labels_affected} label variant(s) shaped by them
            </p>
            <p className="text-xs">
              {report.cited.name} (<Provenance value={report.cited.provenance} />, as of {report.cited.as_of}) vs{' '}
              {report.compared.name} (<Provenance value={report.compared.provenance} />, as of {report.compared.as_of})
            </p>
          </div>
          {report.compared.provenance === 'SIMULATED' && report.compared.note && (
            <p className="rounded border border-fuchsia-300 bg-fuchsia-50 p-3 text-xs text-fuchsia-900">{report.compared.note}</p>
          )}

          <div className="space-y-2 rounded border border-slate-200 bg-white p-4 text-sm">
            <h3 className="font-semibold text-slate-900">Findings</h3>
            <ul className="space-y-1">
              {report.findings.length === 0 && <li className="text-slate-500">No findings.</li>}
              {report.findings.map((f, i) => (
                <li key={`${f.code}-${f.clause ?? ''}-${i}`}>
                  <span className={`font-mono text-xs ${SEVERITY_STYLE[f.severity]}`}>{f.severity} {f.code}</span>{' '}
                  {f.clause && <span className="font-mono text-xs">[{f.clause}]</span>} {f.detail}
                  {f.rules.length > 0 && <span className="text-xs text-slate-500"> · rules: {f.rules.join(', ')}</span>}
                </li>
              ))}
            </ul>
          </div>

          {changed.length > 0 && (
            <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
              <h3 className="font-semibold text-slate-900">Clause differences</h3>
              {changed.map((c) => (
                <div key={c.clause} className="space-y-1">
                  <p>
                    <span className="font-mono">{c.clause}</span>{' '}
                    <span className={`font-mono text-xs ${STATUS_STYLE[c.status]}`}>{c.status}</span>
                    {c.cited_by.length > 0 && <span className="text-xs text-slate-500"> · cited by {c.cited_by.join(', ')}</span>}
                  </p>
                  <ClauseDiff change={c} />
                </div>
              ))}
            </div>
          )}

          {report.rules_to_review.length > 0 && (
            <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
              <h3 className="font-semibold text-slate-900">Rules to re-review and labels they shape today</h3>
              <ul className="space-y-1">
                {report.rules_to_review.map((r) => (
                  <li key={r.rule}>
                    <span className="font-mono">{r.rule}</span> <span className="text-xs text-slate-500">({r.status})</span> ← clause
                    {r.clauses.length > 1 ? 's' : ''} {r.clauses.join(', ')}
                  </li>
                ))}
              </ul>
              <table className="w-full text-left text-xs">
                <thead className="text-slate-500">
                  <tr><th className="py-1">Label variant</th><th>Elements</th><th>Rules</th></tr>
                </thead>
                <tbody>
                  {report.affected_labels.map((a) => (
                    <tr key={a.variant_id} className="border-t">
                      <td className="py-1 font-mono">{a.variant_id}</td>
                      <td className="font-mono">{a.elements.join(', ') || '—'}</td>
                      <td className="font-mono">
                        {a.rules.join(', ')}
                        {a.unresolved_rules.length > 0 && <span className="text-amber-700"> (unknown)</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-xs text-slate-500">
                Nothing is changed here. If review confirms a rule must change, raise it as a governed change (Impact
                Workspace): draft, verify, RA and QA approval, release.
              </p>
            </div>
          )}
          <p className="text-xs text-slate-500">{report.notice} · {report.checker_version}</p>
        </div>
      )}
    </section>
  )
}
