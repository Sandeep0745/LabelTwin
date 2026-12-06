// FR-72 Validation & Judge Mode: verify a rendered revision and show every finding plus the decoded
// barcode against what was required; inject ONE bounded fault into a sandbox copy and watch the
// release gate refuse it. Sandbox copies can never be signed or released.
import { useEffect, useState } from 'react'
import { FAULTS, injectFault, type InjectResult } from '../api/governance'
import { RevisionOptions } from '../components/RevisionOptions'
import {
  fetchFindings,
  fetchLabels,
  hashParam,
  verifyLabel,
  type LabelSummary,
  type Verification,
} from '../api/labels'

const SEV: Record<string, string> = {
  blocking: 'bg-red-100 text-red-800',
  review: 'bg-amber-100 text-amber-900',
  info: 'bg-slate-100 text-slate-600',
}
const VERDICT: Record<string, string> = {
  BLOCKED: 'bg-red-600 text-white',
  REVIEW_REQUIRED: 'bg-amber-500 text-white',
  SELECTED_CHECKS_PASSED: 'bg-emerald-600 text-white',
}

function JudgeMode({ rev }: { rev: string }) {
  const [fault, setFault] = useState<string>('CORRUPT_GTIN')
  const [value, setValue] = useState('')
  const [out, setOut] = useState<InjectResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const hint: Record<string, string> = {
    WRONG_DI: 'a valid 14-digit GTIN, e.g. 00614141702039',
    REMOVE_PHRASE: 'phrase element, e.g. RX_STATEMENT',
    UNKNOWN_FACT: 'fact key, e.g. rx_device',
  }
  return (
    <div className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm">
      <div className="font-semibold">Judge mode (sandbox)</div>
      <p className="text-xs text-slate-700">
        Copies this revision into a sandbox, applies one fault after rendering (same code as the benchmark), verifies it and asks the release gate. The original is not touched.
      </p>
      <div className="flex flex-wrap items-end gap-2">
        <select aria-label="Fault" value={fault} onChange={(e) => setFault(e.target.value)} className="rounded border border-slate-300 px-2 py-1 font-mono text-xs">
          {FAULTS.map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
        {hint[fault] && (
          <input aria-label="Fault value" value={value} onChange={(e) => setValue(e.target.value)} placeholder={hint[fault]} maxLength={64} className="w-72 rounded border border-slate-300 px-2 py-1 text-xs" />
        )}
        <button
          type="button"
          disabled={!rev}
          onClick={() => {
            setError(null)
            setOut(null)
            injectFault(rev, fault, hint[fault] ? value : null)
              .then(setOut)
              .catch((e: unknown) => setError(String(e)))
          }}
          className="rounded bg-amber-700 px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
        >
          Inject and try to release
        </button>
      </div>
      {error && <div className="text-xs text-red-800">{error.replace('Error: ', '')} (sign in first)</div>}
      {out && (
        <div className="space-y-1 text-xs">
          <div>
            <span className="rounded bg-red-600 px-2 py-0.5 font-semibold text-white">{out.gate.allowed ? 'GATE OPEN (unexpected)' : 'RELEASE REFUSED'}</span>{' '}
            verdict {out.verdict.replaceAll('_', ' ')} · sandbox <span className="font-mono">{out.sandbox_revision_id}</span>
          </div>
          <ul className="list-disc pl-5">
            {out.blocking.map((f, i) => (
              <li key={i}><span className="font-mono">{f.check_id}</span> {f.element_key ? `(${f.element_key})` : ''}: {f.message}</li>
            ))}
          </ul>
          <div className="text-slate-600">Gate reasons: {out.gate.reasons.map((r) => r.code).join(', ')}</div>
          <div className="text-slate-500">{out.note}</div>
        </div>
      )}
    </div>
  )
}

export function ValidationView() {
  const [labels, setLabels] = useState<LabelSummary[]>([])
  const [rev, setRev] = useState(() => hashParam('rev') ?? '')
  const [result, setResult] = useState<Verification | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchLabels()
      .then((l) => {
        const real = l.filter((x) => !x.sandbox)
        setLabels(real)
        if (!hashParam('rev') && real[0]) setRev(real[0].revision_id)
      })
      .catch((e: unknown) => setError(String(e)))
  }, [])

  useEffect(() => {
    if (!rev) return
    fetchFindings(rev).then((f) => setResult(f.verdict ? f : null)).catch(() => setResult(null))
  }, [rev])

  const run = () => {
    setBusy(true)
    setError(null)
    verifyLabel(rev)
      .then((r) => {
        setResult(r)
        return fetchLabels().then((l) => setLabels(l.filter((x) => !x.sandbox)))
      })
      .catch((e: unknown) => setError(String(e)))
      .finally(() => setBusy(false))
  }

  const d = result?.decoded
  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Validation &amp; Judge Mode</h2>
        <p className="text-sm text-slate-600">
          Reads the stored PDF back (text layer and positions) and decodes the barcode from the rendered pixels. A pass means “selected checks passed”, never “compliant”.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-2 rounded-md border border-slate-200 bg-white p-4 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Rendered revision</span>
          <select value={rev} onChange={(e) => setRev(e.target.value)} className="rounded border border-slate-300 px-2 py-1 font-mono">
            <RevisionOptions labels={labels} selected={rev} />
          </select>
        </label>
        <button type="button" disabled={busy || !rev} onClick={run} className="rounded bg-slate-900 px-3 py-1.5 font-medium text-white disabled:opacity-50">
          {busy ? 'Verifying…' : 'Verify'}
        </button>
        {labels.length === 0 && <span className="text-xs text-slate-500">No drafts yet: create one in Label Studio.</span>}
      </div>
      {error && <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      {rev && <JudgeMode rev={rev} />}
      {result && (
        <>
          <div className="flex items-center gap-3">
            <span className={`rounded px-3 py-1 text-sm font-semibold ${VERDICT[result.verdict] ?? ''}`}>{result.verdict.replaceAll('_', ' ')}</span>
            <span className="text-sm text-slate-600">
              {result.findings.filter((f) => f.severity === 'blocking').length} blocking · {result.findings.filter((f) => f.severity === 'review').length} review · {result.findings.filter((f) => f.severity === 'info').length} info
            </span>
          </div>
          {d && (
            <div className="rounded-md border border-slate-200 bg-white p-3 text-sm">
              <div className="mb-1 text-xs font-semibold tracking-wide text-slate-500">DECODED FROM THE RENDERED IMAGE</div>
              <div className="font-mono text-xs">
                symbology {d.symbology_identifier} · GS1 {d.is_gs1 ? 'yes' : 'NO'}
                {d.elements && Object.entries(d.elements).map(([ai, v]) => <span key={ai}> · ({ai}) {v}</span>)}
                {d.parse_error && <span className="text-red-700"> · {d.parse_error}</span>}
              </div>
            </div>
          )}
          <table className="w-full overflow-hidden rounded-md border border-slate-200 bg-white text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500">
              <tr><th className="p-2">Severity</th><th className="p-2">Check</th><th className="p-2">Element</th><th className="p-2">Detail</th></tr>
            </thead>
            <tbody>
              {result.findings.map((f, i) => (
                <tr key={i} className="border-t border-slate-100 align-top">
                  <td className="p-2"><span className={`rounded px-1.5 py-0.5 text-xs ${SEV[f.severity] ?? ''}`}>{f.severity}</span></td>
                  <td className="p-2 font-mono text-xs">{f.check_id}</td>
                  <td className="p-2 font-mono text-xs">{f.element_key ?? '—'}</td>
                  <td className="p-2 text-xs text-slate-700">
                    {f.message}
                    {f.expected !== null && f.expected !== undefined && <div className="text-slate-500">expected: {JSON.stringify(f.expected)}</div>}
                    {f.actual !== null && f.actual !== undefined && <div className="text-slate-500">actual: {JSON.stringify(f.actual)}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  )
}
