// Rule-based release risk ranking (FR-49, ADR-033; case study approach #8 "predictive quality").
// A transparent points score per label variant over visible signals, so the riskiest labels are
// looked at first. Not machine learning, not a probability; it never blocks or releases anything.
import { Fragment, useEffect, useState } from 'react'
import { fetchReleaseRisk, type Band, type ReleaseRiskReport } from '../api/releaseRisk'
import { useSession } from '../components/session-context'

const BAND_STYLE: Record<Band, string> = {
  HIGH: 'bg-red-100 text-red-800 border-red-300',
  MEDIUM: 'bg-amber-100 text-amber-900 border-amber-300',
  LOW: 'bg-emerald-100 text-emerald-800 border-emerald-300',
}

function BandChip({ band }: { band: Band }) {
  return <span className={`rounded border px-1.5 py-0.5 font-mono text-xs ${BAND_STYLE[band]}`}>{band}</span>
}

export function ReleaseRisk() {
  const { me } = useSession()
  const [report, setReport] = useState<ReleaseRiskReport>()
  const [product, setProduct] = useState('')
  const [band, setBand] = useState<'' | Band>('')
  const [open, setOpen] = useState<string>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // Products from the unfiltered answer, so another product can be picked after filtering.
  const [products, setProducts] = useState<string[]>([])

  function show(r: ReleaseRiskReport, filtered: boolean) {
    setReport(r)
    if (!filtered) setProducts([...new Set(r.variants.map((v) => v.product_id))].sort())
  }

  async function load(p: string) {
    setBusy(true)
    setError('')
    try {
      show(await fetchReleaseRisk(p || undefined), Boolean(p))
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (!me) return
    fetchReleaseRisk().then((r) => show(r, false)).catch((e: unknown) => setError(String(e)))
  }, [me])

  const rows = report?.variants.filter((v) => !band || v.band === band) ?? []

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Release Risk</h2>
        <p className="text-sm text-slate-500">
          Rule-based and advisory. Ranks label variants before release by
          signals you can see: open obligations, unknowns, unapproved wording, rule and source changes, look-alike
          sibling packs and verifier findings. A triage order, not a prediction model.
        </p>
      </div>
      {!me && <p className="text-sm text-amber-700">Sign in to see the ranking.</p>}
      {error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {me && !report && !error && <p role="status" className="text-sm text-slate-600">Checking every label. This takes a few seconds…</p>}

      {report && (
        <>
          <p className="rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">{report.notice}</p>

          <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
            <h3 className="font-semibold text-slate-900">By SKU (highest variant score)</h3>
            <div className="flex flex-wrap gap-2">
              {report.skus.map((s) => (
                <div key={s.sku} className="rounded border border-slate-200 px-3 py-2">
                  <p className="font-mono text-xs">{s.sku}</p>
                  <p>
                    <BandChip band={s.band} /> <span className="font-semibold">{s.max_score}</span>
                    <span className="text-xs text-slate-500">
                      {' '}· {s.high ?? 0} high · {s.medium ?? 0} medium · {s.low ?? 0} low of {s.variants}
                    </span>
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
            <div className="flex flex-wrap items-end gap-3">
              <h3 className="mr-auto font-semibold text-slate-900">Label variants, highest risk first (as of {report.as_of})</h3>
              <label className="grid gap-1 text-xs">
                Product
                <select className="rounded border px-2 py-1" value={product} disabled={busy}
                  onChange={(e) => { setProduct(e.target.value); void load(e.target.value) }}>
                  <option value="">All</option>
                  {products.map((p) => <option key={p}>{p}</option>)}
                </select>
              </label>
              <label className="grid gap-1 text-xs">
                Band
                <select className="rounded border px-2 py-1" value={band} onChange={(e) => setBand(e.target.value as '' | Band)}>
                  <option value="">All</option>
                  <option>HIGH</option>
                  <option>MEDIUM</option>
                  <option>LOW</option>
                </select>
              </label>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500">
                <tr><th className="py-1">#</th><th>Label variant</th><th>Score</th><th>Main reasons</th><th>Latest draft</th></tr>
              </thead>
              <tbody>
                {rows.map((v) => (
                  <Fragment key={v.variant_id}>
                    <tr className="cursor-pointer border-t align-top hover:bg-slate-50" onClick={() => setOpen(open === v.variant_id ? undefined : v.variant_id)}>
                      <td className="py-1.5 pr-2 text-slate-500">{v.rank}</td>
                      <td className="whitespace-nowrap pr-3 font-mono">{v.variant_id}</td>
                      <td className="pr-3"><BandChip band={v.band} /> <span className="font-semibold">{v.score}</span></td>
                      <td className="pr-3">
                        {v.signals.length === 0 ? <span className="text-slate-400">nothing open</span> :
                          v.signals.slice(0, 3).map((s) => `${s.code} ×${s.count}`).join(' · ')}
                        {v.signals.length > 3 && <span className="text-slate-400"> · +{v.signals.length - 3} more</span>}
                      </td>
                      <td className="text-slate-500">
                        {v.latest_revision ? `${v.latest_revision.revision} · ${v.latest_revision.status}` : '—'}
                      </td>
                    </tr>
                    {open === v.variant_id && (
                      <tr className="bg-slate-50">
                        <td />
                        <td colSpan={4} className="py-2">
                          <p className="mb-1 text-slate-500">Label in effect: revision {v.label_in_effect}. Points per signal (capped):</p>
                          <ul className="space-y-1">
                            {v.signals.map((s) => (
                              <li key={s.code}>
                                <span className="font-mono">{s.code}</span> +{s.points}
                                {s.capped && <span className="text-slate-500"> (capped)</span>} · {s.label}
                                <ul className="ml-4 list-disc text-slate-600">
                                  {s.items.map((item, i) => <li key={i} className="font-mono">{item}</li>)}
                                </ul>
                              </li>
                            ))}
                          </ul>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
            <p className="text-xs text-slate-500">Click a row for every reason and item.</p>
          </div>

          <details className="rounded border border-slate-200 bg-white p-4 text-sm">
            <summary className="cursor-pointer font-semibold text-slate-900">
              Scoring policy v{report.policy.version} ({report.policy.reviewer_kind}, {report.policy.written_by})
            </summary>
            <p className="mt-2 text-xs text-slate-500">
              score = Σ min(count × points, cap) · HIGH ≥ {report.policy.bands.high} · MEDIUM ≥ {report.policy.bands.medium} ·
              recent rule change = within {report.policy.recent_rule_days} days
            </p>
            <table className="mt-2 w-full text-left text-xs">
              <thead className="text-slate-500"><tr><th className="py-1">Signal</th><th>Points</th><th>Cap</th><th>Meaning</th></tr></thead>
              <tbody>
                {Object.entries(report.policy.signals).map(([code, w]) => (
                  <tr key={code} className="border-t">
                    <td className="py-1 font-mono">{code}</td><td>{w.points}</td><td>{w.cap}</td><td>{w.label}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
    </section>
  )
}
