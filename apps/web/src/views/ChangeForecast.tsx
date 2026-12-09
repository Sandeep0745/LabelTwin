// Change forecast (FR-80, ADR-050; case study approach #8): pick a rule change and see which labels in
// effect would fail. The API runs every change through the ordinary rule engine; nothing is mocked.
import { useEffect, useState } from 'react'
import { fetchForecast, HANDOVER, type ForecastReport, type ForecastRow, type Handover } from '../api/forecast'
import { ForecastMap } from '../components/ForecastMap'
import { problems, shortTitle, type Problem } from '../components/forecast-text'
import { labelName, LANGUAGE } from '../components/label-state'
import { useSession } from '../components/session-context'

const KIND: Record<ForecastRow['kind'], string> = {
  NEW_RULE: 'New rule, not in effect yet',
  RULE_TEXT: 'Rule in effect today, with another text',
  PRODUCT: 'Product change',
}
const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'

function Detail({ report, row, label, onLabel }: {
  report: ForecastReport
  row: ForecastRow
  label: string | null
  onLabel: (id: string | null) => void
}) {
  const redo = row.fails + row.review
  const found = new Map<string, Problem & { labels: number }>()
  const cells = label ? [row.cells[label]] : Object.values(row.cells)
  for (const cell of cells)
    for (const p of cell ? problems(cell) : []) {
      const key = p.part + p.what
      found.set(key, { ...p, labels: (found.get(key)?.labels ?? 0) + 1 })
    }
  const list = [...found.values()].sort((a, b) => Number(b.fails) - Number(a.fails) || b.labels - a.labels)
  const { change } = row

  const check = () => {
    if (!change) return
    const h: Handover = { title: shortTitle(row.title), product: report.product, change }
    sessionStorage.setItem(HANDOVER, JSON.stringify(h))
    window.location.hash = 'impact'
  }

  return (
    <div aria-live="polite" className={`${PANEL} grid gap-x-8 gap-y-5 lg:min-h-[15.5rem] lg:grid-cols-[17rem_minmax(0,1fr)_19rem] lg:shadow-xl lg:shadow-black/40`}>
      <div key={row.id} className="rise">
        <p className="text-xs text-slate-500">{KIND[row.kind]}</p>
        <h3 className="mt-0.5 leading-snug font-semibold text-balance text-slate-900">{shortTitle(row.title)}</h3>
        <p className="mt-3 flex items-center gap-3">
          <span className={`text-6xl leading-none font-semibold tabular-nums [font-stretch:112%] ${row.fails ? 'text-red-500' : 'text-slate-900'}`}>{row.fails}</span>
          <span className="text-sm leading-tight text-slate-700">of {report.labels.length} labels<br />would fail</span>
        </p>
        <div className="mt-3 flex h-2 gap-0.5" aria-hidden="true">
          {([['bg-st-blocked', row.fails], ['bg-st-waiting', row.review], ['bg-slate-200', row.same]] as const).map(([color, n]) =>
            n > 0 && <span key={color} className={`rounded-sm ${color}`} style={{ flexGrow: n }} />)}
        </div>
        <p className="mt-1.5 text-xs text-slate-600">{row.review} for a person to look at, {row.same} with nothing new</p>
      </div>

      <div className="min-w-0">
        <label className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-semibold text-slate-900">
          What would be wrong on
          <select className="max-w-full rounded border px-2 py-1 text-sm font-normal" value={label ?? ''} onChange={(e) => onLabel(e.target.value || null)}>
            <option value="">all labels</option>
            {report.labels.map((v) => <option key={v.variant_id} value={v.variant_id}>{v.sku}, {labelName(v)}</option>)}
          </select>
        </label>
        {list.length === 0 && <p className="mt-3 text-sm text-slate-600">Nothing new on this label.</p>}
        <ul key={row.id + (label ?? '')} className="rise mt-3 grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2">
          {list.map((p) => (
            <li key={p.part + p.what} className="flex gap-2.5">
              <span aria-hidden="true" className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${p.fails ? 'bg-st-blocked' : 'bg-st-waiting'}`} />
              <span>
                <span className="font-semibold text-slate-900">{p.part}</span>{' '}
                <span className="text-slate-600">{p.what}{!label && p.labels < redo ? `, ${p.labels} ${p.labels === 1 ? 'label' : 'labels'}` : ''}</span>
              </span>
            </li>
          ))}
        </ul>
        {label && (
          <a href={`#studio?variant=${encodeURIComponent(label)}`} className="mt-3 inline-block text-sm underline decoration-slate-300 underline-offset-4 hover:text-accent">Open this label in the studio</a>
        )}
        {row.citations.length > 0 && (
          <details className="mt-3 text-xs text-slate-600">
            <summary className="cursor-pointer">Source in the law or guidance</summary>
            <ul className="mt-1 space-y-1">{row.citations.map((c) => <li key={c}>{c}</li>)}</ul>
          </details>
        )}
      </div>

      <div className="flex flex-col text-sm">
        <h4 className="font-semibold text-slate-900">What it would take</h4>
        <ul className="mt-2 mb-4 space-y-1.5 text-slate-700">
          {redo > 0 && <li>{redo} {redo === 1 ? 'label' : 'labels'} to work on. Each new version needs an RA and a QA signature.</li>}
          {wording(row).map(([phrase, languages]) => (
            <li key={phrase}>
              Wording to write first: <a className="font-mono text-xs underline decoration-slate-300 underline-offset-4 hover:text-accent" href="#wording">{phrase}</a> in {languages.join(', ')}
            </li>
          ))}
          {row.kind === 'RULE_TEXT' && <li>The new text is not known yet, so everything this rule asks for today counts as out of date.</li>}
        </ul>
        {change && (
          <button type="button" onClick={check} className="mt-auto w-full rounded-md bg-slate-900 px-4 py-2.5 font-semibold text-white">
            Check in the Impact Workspace
          </button>
        )}
      </div>
    </div>
  )
}

function wording(row: ForecastRow): [string, string[]][] {
  const out = new Map<string, string[]>()
  for (const w of row.missing_wording) out.set(w.phrase_key, [...(out.get(w.phrase_key) ?? []), LANGUAGE[w.language] ?? w.language])
  return [...out]
}

export function ChangeForecast() {
  const { me } = useSession()
  const signedIn = me !== null
  const [product, setProduct] = useState('CVC-7020')
  const [report, setReport] = useState<ForecastReport | null>(null)
  const [error, setError] = useState('')
  // '#forecast?change=rule-text:US-RX-ONLY' opens with that row (a link from a regulation alert).
  const [picked, setPicked] = useState<{ row: string | null; label: string | null }>(() => ({
    row: new URLSearchParams(window.location.hash.split('?')[1]).get('change'),
    label: null,
  }))

  useEffect(() => {
    if (!signedIn) return
    let active = true
    fetchForecast(product)
      .then((r) => { if (active) setReport(r) })
      .catch((e: unknown) => { if (active) setError(String(e).replace('Error: ', '')) })
    return () => { active = false }
  }, [signedIn, product])

  const row = report?.rows.find((r) => r.id === picked.row) ?? report?.rows[0]

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2>If this changes, which labels fail?</h2>
          <p className="mt-1 text-sm text-slate-600">
            Every possible change below was tried on every label in effect, with the rules that check the labels today. Choose a row to see what would be wrong.
          </p>
        </div>
        {report && report.products.length > 1 && (
          <label className="grid gap-1 text-xs text-slate-600">
            Product
            <select
              className="rounded border px-2 py-1.5 text-sm"
              value={product}
              onChange={(e) => {
                setProduct(e.target.value)
                setReport(null)
                setError('')
                setPicked({ row: null, label: null })
              }}
            >
              {report.products.map((p) => <option key={p}>{p}</option>)}
            </select>
          </label>
        )}
      </div>

      {!signedIn && <p className="text-sm text-amber-700">Sign in to see the forecast.</p>}
      {error && <p role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {signedIn && !report && !error && (
        <div role="status" className={`${PANEL} relative overflow-hidden py-16 text-center text-sm text-slate-700`}>
          <span aria-hidden="true" className="sweep absolute inset-y-0 left-0 w-1/5 bg-gradient-to-r from-transparent via-accent/25 to-transparent" />
          Trying every change on every label…
        </div>
      )}

      {signedIn && report && row && (
        <>
          <div className="z-[5] lg:sticky lg:top-14">
            <Detail report={report} row={row} label={picked.label} onLabel={(label) => setPicked({ row: row.id, label })} />
          </div>
          <div className={PANEL}>
            <ForecastMap key={report.product} report={report} row={row.id} label={picked.label} onPick={(r, label) => setPicked({ row: r, label })} />
          </div>
          <p className="max-w-[90ch] text-xs text-slate-600">{report.notice}</p>
          {report.skipped.length > 0 && (
            <p className="text-xs text-slate-600">
              Not calculated: {report.skipped.map((s) => `${shortTitle(s.title)} (${s.reason})`).join('; ')}.
            </p>
          )}
        </>
      )}
    </section>
  )
}
