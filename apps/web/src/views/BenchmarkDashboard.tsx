// Benchmark Dashboard (FR-75, P1): every number is read from a committed run folder through
// GET /api/v1/benchmarks/{run_id}; nothing is typed in here. Raw x/n first, then the interval.
// Each run says what kind of evidence it is, and its manifest is re-checked on every load.
import { useEffect, useState } from 'react'
import { fetchRun, fetchRuns, type ClusterRate, type Rate, type RunDetail, type RunHeader, type RunKind } from '../api/benchmarks'

const KIND_STYLE: Record<RunKind, string> = {
  PRE_REGISTERED: 'bg-slate-900 text-white',
  REPRODUCIBILITY_RERUN: 'bg-sky-100 text-sky-900',
  POST_HOC: 'bg-amber-200 text-amber-900',
  LATER_RUN: 'bg-violet-100 text-violet-900',
  DEV_SELF_TEST: 'bg-slate-200 text-slate-700',
  OTHER: 'bg-slate-200 text-slate-700',
}

const pct = (v: number) => v.toFixed(3)

function isRate(v: unknown): v is Rate {
  return typeof v === 'object' && v !== null && 'x' in v && 'n' in v
}

function RateCell({ r }: { r: unknown }) {
  if (!isRate(r)) return <td className="p-2 text-slate-400">—</td>
  return (
    <td className="p-2">
      <span className="font-medium text-slate-900">
        {r.x}/{r.n}
      </span>
      {r.ci95 && (
        <span className="ml-1 text-xs text-slate-500">
          ({pct(r.ci95[0])}–{pct(r.ci95[1])})
        </span>
      )}
    </td>
  )
}

function ClusterCell({ c }: { c: ClusterRate | undefined }) {
  if (!c) return <td className="p-2 text-slate-400">—</td>
  return (
    <td className="p-2 text-xs" title={c.method ?? c.note ?? ''}>
      {c.ci95 ? (
        <>
          {pct(c.ci95[0])}–{pct(c.ci95[1])} <span className="text-slate-500">· {c.clusters} clusters</span>
        </>
      ) : (
        <span className="text-amber-800">no interval: {c.clusters} cluster(s)</span>
      )}
    </td>
  )
}

const T2_ROWS: [string, string, string][] = [
  ['Newly unmet elements (primary)', 'primary_newly_unmet_recall', 'newly_unmet_recall'],
  ['Impacted variants, recall', 'variant_recall', 'variants_impacted_recall'],
  ['Existing elements needing attention, recall', 'existing_element_recall', 'existing_elements_recall'],
  ['Impacted variants, precision', 'variant_precision', ''],
]

const T1_ROWS: [string, string, string][] = [
  ['VariantSafe verifier: faults blocked', 'F_label_blocking_recall', 'F_label_blocking_recall'],
  ['… blocked for the expected reason', 'F_right_reason', ''],
  ['… correct labels wrongly blocked', 'F_false_alarm_rate', 'F_false_alarm_rate'],
  ['Artwork diff B1: faults flagged', 'B1_flag_recall', 'B1_flag_recall'],
  ['… correct labels flagged', 'B1_flags_on_clean', ''],
  ['Ablation: verifier without barcode decoding', 'ablation_minus_barcode_decode_recall', ''],
]

export function BenchmarkDashboard() {
  const [runs, setRuns] = useState<RunHeader[]>([])
  const [id, setId] = useState('')
  const [run, setRun] = useState<RunDetail | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    fetchRuns()
      .then((rs) => {
        setRuns(rs)
        const headline = rs.find((r) => r.kind === 'PRE_REGISTERED') ?? rs[rs.length - 1]
        if (headline) setId(headline.run_id)
      })
      .catch((e: unknown) => setMsg(String(e)))
  }, [])

  useEffect(() => {
    if (!id) return
    fetchRun(id).then(setRun).catch((e: unknown) => setMsg(String(e)))
  }, [id])

  const t1 = run?.summary?.T1 ?? {}
  const t2 = run?.summary?.T2
  const c1 = run?.cluster_ci?.T1 ?? {}
  const c2 = run?.cluster_ci?.T2 ?? {}
  const hasB3 = t2 !== undefined && 'variant_recall_B3' in t2

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Benchmark Dashboard</h2>
        <p className="text-sm text-slate-600">
          Every number below is read from a committed run folder (<code className="font-mono text-xs">artifacts/evaluation/</code>), raw x/n first with a Wilson 95% interval that assumes independent items. All data comes from one synthetic product family; the answer keys, fault injector, verifier and rules share one author (human spot-check pending).
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3 rounded-md border border-slate-200 bg-white p-4 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Run</span>
          <select value={id} onChange={(e) => {
              setRun(null)
              setId(e.target.value)
            }} className="rounded border border-slate-300 px-2 py-1 font-mono text-xs">
            {runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                [{r.kind.replaceAll('_', ' ')}] {r.run_id}
              </option>
            ))}
          </select>
        </label>
        {run && (
          <span className={`rounded px-2 py-1 text-xs font-semibold ${KIND_STYLE[run.kind]}`}>{run.kind_label}</span>
        )}
      </div>

      {msg && <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{msg.replace('Error: ', '')}</div>}

      {run && (
        <>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-2 rounded-md border border-slate-200 bg-white p-4 text-sm sm:grid-cols-4">
            {[
              ['Commit', `${run.commit}${run.dirty ? ' (dirty tree)' : ' (clean)'}`],
              ['Split · seed', `${run.split} · ${run.seed}`],
              ['Started (UTC)', run.started_utc?.replace('T', ' ').slice(0, 19) ?? '—'],
              ['Governance (T4)', run.summary?.T4 ? `${run.summary.T4.passed}/${run.summary.T4.tests} passed` : 'not run'],
            ].map(([k, v]) => (
              <div key={k}>
                <dt className="text-xs text-slate-500">{k}</dt>
                <dd className="font-medium text-slate-900">{v}</dd>
              </div>
            ))}
          </dl>

          <div
            className={`rounded-md border p-3 text-sm ${run.manifest.verified ? 'border-slate-200 bg-white text-slate-700' : 'border-red-300 bg-red-50 text-red-800'}`}
          >
            <b>Manifest check:</b>{' '}
            {run.manifest.verified
              ? `all ${run.manifest.files} files match manifest.sha256 (re-checked just now).`
              : `FAILED: changed ${run.manifest.mismatched.join(', ') || 'none'}; not listed ${run.manifest.unlisted.join(', ') || 'none'}. Do not cite this run.`}
          </div>

          {run.kind === 'DEV_SELF_TEST' && (
            <div className="rounded-md border border-slate-300 bg-slate-100 p-3 text-sm text-slate-700">
              Dev self-test: tiny dev split, used to check the harness. These are not results.
            </div>
          )}

          {t2 && (
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-800">
                T2 change impact · {Array.isArray(t2.events) ? t2.events.length : '?'} events · disagreements with the frozen key:{' '}
                {String(t2.disagreements_with_answer_key)}
              </h3>
              <table className="w-full overflow-hidden rounded-md border border-slate-200 bg-white text-left text-sm">
                <thead className="bg-slate-50 text-xs text-slate-500">
                  <tr>
                    <th className="p-2">Metric</th>
                    <th className="p-2">VariantSafe (F)</th>
                    <th className="p-2">Where-used (B2)</th>
                    {hasB3 && <th className="p-2">Rules re-run (B3, post-hoc)</th>}
                    {run.cluster_ci && <th className="p-2">F clustered 95% (post-hoc)</th>}
                  </tr>
                </thead>
                <tbody>
                  {T2_ROWS.map(([label, key, ckey]) => (
                    <tr key={key} className="border-t border-slate-100">
                      <td className="p-2 text-slate-700">{label}</td>
                      <RateCell r={t2[`${key}_F`]} />
                      <RateCell r={t2[`${key}_B2`]} />
                      {hasB3 && <RateCell r={t2[`${key}_B3`]} />}
                      {run.cluster_ci && (ckey ? <ClusterCell c={c2[`${ckey}_F`]} /> : <td className="p-2 text-slate-400">—</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-xs text-slate-500">
                B2 and B3 cannot name an element that no label carries yet, so their 0 on the primary metric is structural. The newly unmet pairs all come from one event.
              </p>
              {t2.ablations && (
                <table className="w-full overflow-hidden rounded-md border border-slate-200 bg-white text-left text-sm">
                  <thead className="bg-slate-50 text-xs text-slate-500">
                    <tr>
                      <th className="p-2">Ablation (pre-declared)</th>
                      <th className="p-2">Newly unmet</th>
                      <th className="p-2">Impacted variants</th>
                      <th className="p-2">Existing elements</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(t2.ablations).map(([name, a]) => (
                      <tr key={name} className="border-t border-slate-100">
                        <td className="p-2 font-mono text-xs text-slate-700">{name}</td>
                        <RateCell r={a.newly_unmet_recall} />
                        <RateCell r={a.variant_recall} />
                        <RateCell r={a.existing_element_recall} />
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-slate-800">
              T1 artwork faults · {String(t1.artifacts)} artifacts ({String(t1.clean_labels)} correct, {String(t1.fault_instances)} faulty)
            </h3>
            <table className="w-full overflow-hidden rounded-md border border-slate-200 bg-white text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500">
                <tr>
                  <th className="p-2">Metric</th>
                  <th className="p-2">x/n (Wilson 95%)</th>
                  {run.cluster_ci && <th className="p-2">Clustered 95% (post-hoc)</th>}
                </tr>
              </thead>
              <tbody>
                {T1_ROWS.map(([label, key, ckey]) => (
                  <tr key={key} className="border-t border-slate-100">
                    <td className="p-2 text-slate-700">{label}</td>
                    <RateCell r={t1[key]} />
                    {run.cluster_ci && (ckey ? <ClusterCell c={c1[ckey]} /> : <td className="p-2 text-slate-400">—</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {run.summary?.T5 && (
            <p className="text-sm text-slate-700">
              <b>Determinism (T5):</b>{' '}
              {Object.entries(run.summary.T5)
                .map(([k, r]) => `${k.replaceAll('_', ' ')} ${r.x}/${r.n}`)
                .join(' · ')}
            </p>
          )}
          {run.cluster_ci && <p className="text-xs text-slate-500">{run.cluster_ci.note}</p>}
        </>
      )}
    </section>
  )
}
