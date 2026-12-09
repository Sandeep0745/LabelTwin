// Regulation Watch (FR-48, FR-77; ADR-032, ADR-046; case study approach #5): a timer compares the law
// texts our rules use with newer saved ones and raises alerts. A person sees the changed words, the
// rules and the labels, and acknowledges with a reason. Nothing here changes a rule or a label.
import { useCallback, useEffect, useState } from 'react'
import {
  acknowledgeAlert, fetchSources, fetchWatch, runRecheck,
  type RecheckReport, type SourceAlert, type SourceList, type WatchState,
} from '../api/sources'
import { SourceTimeline } from '../components/SourceTimeline'
import { useSession } from '../components/session-context'
import { moment, sourceName } from '../components/source-text'
import { ForecastLink, RecheckResult } from './SourceRecheck'

const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
const every = (minutes: number) => (minutes % 60 === 0 ? `${minutes / 60} hours` : `${minutes} minutes`)

function AlertCard({ a, busy, waiting, onShow, onDone }: {
  a: SourceAlert
  busy: boolean
  waiting: ReadonlySet<string> // proposed rules: not in effect yet
  onShow: () => void
  onDone: () => void
}) {
  const { me } = useSession()
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const damaged = a.verdict === 'CANNOT_COMPARE'
  return (
    <li className="flex flex-col rounded-lg border border-slate-100 border-l-4 border-l-st-waiting bg-white p-5 text-sm">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="text-slate-600">{sourceName(a.source)}</span>
        {a.provenance === 'SIMULATED' && <span className="rounded bg-fuchsia-100 px-2 py-0.5 text-xs text-fuchsia-800">Simulated text, not law</span>}
      </div>
      <h4 className="mt-1 text-xl font-semibold text-slate-900">{damaged ? 'A saved text is damaged' : `${a.clauses.join(', ')} changed`}</h4>
      <p className="mt-1 text-slate-700">{a.labels.length} labels and {a.rules.length} {a.rules.length === 1 ? 'rule' : 'rules'} depend on it. Found by the timer on {moment(a.raised_at)}.</p>
      {a.rules.length > 0 && (
        <details className="mt-3">
          <summary className="cursor-pointer text-slate-700">Rules to review</summary>
          <ul className="mt-2 space-y-1">
            {a.rules.map((r) => (
              <li key={r} className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="font-mono text-xs">{r.split('@')[0]}</span><ForecastLink rule={r} waiting={waiting.has(r)} />
              </li>
            ))}
          </ul>
        </details>
      )}
      <div className="mt-auto pt-4">
        {!damaged && (
          <button type="button" disabled={busy} onClick={onShow} className="rounded-md bg-slate-900 px-4 py-2 font-semibold text-white disabled:opacity-50">
            {busy ? 'Comparing…' : 'Show the changed words'}
          </button>
        )}
        {me?.role === 'RA' ? (
          <form
            className="mt-3 flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              setError('')
              acknowledgeAlert(a.id, reason).then(onDone).catch((err: unknown) => setError(String(err).replace('Error: ', '')))
            }}
          >
            <input aria-label="Reason" value={reason} maxLength={1000} onChange={(e) => setReason(e.target.value)} placeholder="What did you check or start?" className="min-w-[14rem] flex-1 rounded border border-slate-300 px-2 py-1.5" />
            <button type="submit" disabled={reason.trim().length < 3} className="rounded border border-slate-400 px-3 py-1.5 disabled:opacity-50">Mark as reviewed</button>
          </form>
        ) : (
          <p className="mt-2 text-xs text-slate-500">An RA marks it as reviewed, with a reason.</p>
        )}
        {error && <p role="alert" className="mt-2 text-red-800">{error}</p>}
      </div>
    </li>
  )
}

export function RegulationWatch() {
  const { me } = useSession()
  const signedIn = me !== null
  const [w, setWatch] = useState<WatchState | null>(null)
  const [list, setList] = useState<SourceList | null>(null)
  const [chosen, setChosen] = useState<{ source: string; version: string | null } | null>(null)
  const [report, setReport] = useState<RecheckReport | null>(null)
  const [busy, setBusy] = useState<string | null>(null) // the version that is being compared
  const [error, setError] = useState('')

  const load = useCallback(() => {
    fetchWatch().then(setWatch).catch(() => undefined)
  }, [])
  useEffect(() => {
    if (!signedIn) return
    load()
    fetchSources().then(setList).catch((e: unknown) => setError(String(e)))
    const timer = setInterval(load, 30_000)
    return () => clearInterval(timer)
  }, [signedIn, load])

  const compare = (source: string, version: string) => {
    if (busy) return
    setChosen({ source, version })
    setBusy(version)
    setError('')
    setReport(null)
    runRecheck(source, version)
      .then(setReport)
      .catch((e: unknown) => setError(String(e).replace('Error: ', '')))
      .finally(() => setBusy(null))
  }

  const open = w?.alerts.filter((a) => a.acknowledged_at === null) ?? []
  const closed = w?.alerts.filter((a) => a.acknowledged_at !== null) ?? []
  const waiting = new Set(list?.sources.flatMap((s) => Object.values(s.cited_clauses).flatMap((c) => c.proposed_rules)))
  const problems = w?.last_check?.results.filter((r) => r.problem || r.online.startsWith('NOT CHECKED')) ?? []

  return (
    <section className="space-y-6">
      <div>
        <h2>Regulation Watch</h2>
        <p className="mt-1 text-sm text-slate-600">
          When a law our labels depend on changes, you see the changed words, the rules that cite them and the labels those rules shape. A person decides what to do; nothing changes by itself.
        </p>
      </div>
      {!signedIn && <p className="text-sm text-amber-700">Sign in to see the watched texts.</p>}
      {error && <p role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {signedIn && w && list && (
        <>
          <div className={PANEL}>
            <div className="mb-4 flex flex-wrap items-baseline gap-x-4 gap-y-1">
              <h3 className="font-semibold text-slate-900">{list.sources.length} official texts, {w.on ? `checked every ${every(w.every_minutes)}` : 'automatic check is off'}</h3>
              <span className="text-xs text-slate-600">
                {w.online ? 'Asks the official US and EU sites for newer text.' : 'Compares the saved texts; asking the official sites is switched off here.'}
                {w.next_check && ` Next check ${moment(w.next_check)}.`}
              </span>
            </div>
            <SourceTimeline
              sources={list.sources}
              watch={w}
              chosen={chosen}
              onChoose={(p) => {
                if (p.version) compare(p.source, p.version)
                else if (!busy) { setChosen(p); setReport(null) }
              }}
            />
            {busy && <p className="mt-2 text-sm text-accent">Comparing the two texts…</p>}
            {problems.length > 0 && (
              <p className="mt-2 text-sm text-red-800">Not fully checked: {problems.map((r) => `${sourceName(r.source)} (${r.problem ?? r.online})`).join('; ')}</p>
            )}
          </div>

          <div>
            <h3 className="mb-3 font-semibold text-slate-900">{open.length === 0 ? 'No open alerts' : `${open.length} ${open.length === 1 ? 'change' : 'changes'} to review`}</h3>
            <ul className="grid gap-4 lg:grid-cols-2">
              {open.map((a) => (
                <AlertCard
                  key={a.id}
                  a={a}
                  busy={busy === a.version}
                  waiting={waiting}
                  onShow={() => compare(a.source, a.version)}
                  onDone={() => { load(); window.dispatchEvent(new Event('regulation-alerts')) }}
                />
              ))}
            </ul>
            {closed.length > 0 && (
              <details className="mt-4 text-sm text-slate-700">
                <summary className="cursor-pointer">Reviewed changes ({closed.length})</summary>
                <ul className="mt-2 space-y-2">
                  {closed.map((a) => (
                    <li key={a.id}>
                      <span className="text-slate-900">{a.clauses.join(', ')}</span>, {sourceName(a.source)}{a.provenance === 'SIMULATED' ? ' (simulated text, not law)' : ''}: reviewed by {a.acknowledged_by} on {moment(a.acknowledged_at ?? a.raised_at)}, “{a.reason}”
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>

          {report && <RecheckResult key={report.compared.name} report={report} />}

          <details className={`${PANEL} text-sm`}>
            <summary className="cursor-pointer font-semibold text-slate-900">Which clause is behind which rule</summary>
            <div className="mt-4 grid gap-x-8 gap-y-5 lg:grid-cols-2">
              {list.sources.map((s) => (
                <div key={s.source}>
                  <h4 className="text-slate-900">{sourceName(s.source, s.title)}</h4>
                  <p className="text-xs text-slate-500">
                    {s.title}. Text as of {s.as_of}, {s.provenance}, {s.integrity_ok ? 'file unchanged since it was saved' : <b className="text-red-700">FILE CHANGED SINCE IT WAS SAVED</b>}.
                  </p>
                  <ul className="mt-2 space-y-1 text-xs">
                    {Object.entries(s.cited_clauses).filter(([, c]) => c.active_rules.length + c.proposed_rules.length > 0).map(([clause, c]) => (
                      <li key={clause} className="grid grid-cols-[8rem_1fr] gap-3">
                        <span className="text-slate-900">{clause}</span>
                        <span className="font-mono text-slate-600">
                          {[...c.active_rules, ...c.proposed_rules.map((r) => `${r} (not in effect)`)].join(', ')}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </details>
          <p className="max-w-[90ch] text-xs text-slate-600">{w.notice}</p>
        </>
      )}
    </section>
  )
}
