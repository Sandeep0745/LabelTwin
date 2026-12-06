// Compliance check of an uploaded label PDF (FR-45, ADR-029). Rule-based and advisory: it shows
// which required elements were found, missing, altered or could not be read, with the rule behind
// each one. It never signs, approves or releases anything, and the file is not stored.
import { useEffect, useMemo, useState } from 'react'
import { fetchVariants, type Variant } from '../api/labels'
import {
  checkUpload,
  type CheckFinding,
  type ElementStatus,
  type UploadCheckResult,
} from '../api/compliance'
import { useSession } from '../components/session-context'

const VERDICT_STYLE: Record<UploadCheckResult['verdict'], string> = {
  BLOCKED: 'bg-red-100 text-red-800 border-red-300',
  REVIEW_REQUIRED: 'bg-amber-100 text-amber-900 border-amber-300',
  SELECTED_CHECKS_PASSED: 'bg-emerald-100 text-emerald-800 border-emerald-300',
}
const VERDICT_TEXT: Record<UploadCheckResult['verdict'], string> = {
  BLOCKED: 'Blocked: required content missing or wrong',
  REVIEW_REQUIRED: 'Review required: some items could not be confirmed',
  SELECTED_CHECKS_PASSED: 'Selected checks passed (not a compliance determination)',
}
const STATUS_STYLE: Record<ElementStatus, string> = {
  FOUND: 'text-emerald-700',
  MISSING: 'text-red-700 font-semibold',
  MISMATCH: 'text-red-700 font-semibold',
  NOT_APPROVED: 'text-red-700',
  UNKNOWN: 'text-amber-700',
}
const SEVERITY_STYLE: Record<CheckFinding['severity'], string> = {
  blocking: 'text-red-700',
  review: 'text-amber-700',
  info: 'text-slate-500',
}

const show = (v: unknown): string =>
  v === null || v === undefined ? '' : typeof v === 'string' ? v : JSON.stringify(v)

// GS1 element strings read (01) first. JavaScript lists number-like keys ('10', '17') before '01',
// so order them explicitly instead of relying on object key order.
const AI_ORDER: Record<string, number> = { '01': 0, '11': 1, '17': 2, '10': 3, '21': 4 }
const AI_NAME: Record<string, string> = { '17': 'expiry', '10': 'lot', '11': 'production date', '21': 'serial' }
const gs1 = (elements: Record<string, string>): string =>
  Object.entries(elements)
    .sort(([a], [b]) => (AI_ORDER[a] ?? 9) - (AI_ORDER[b] ?? 9) || a.localeCompare(b))
    .map(([ai, v]) => `(${ai})${v}`)
    .join('')

const expectedText = (kind: string, v: unknown): string => {
  if (kind !== 'barcode' || v === null || typeof v !== 'object') return show(v)
  const udi = v as { '01'?: string; requires?: string[] }
  const extra = (udi.requires ?? []).map((ai) => ` + ${AI_NAME[ai] ?? 'AI'} (${ai})`).join('')
  return `GS1 DataMatrix: GTIN (01)${udi['01'] ?? '?'}${extra}`
}

export function ComplianceCheck() {
  const { me } = useSession()
  const [variants, setVariants] = useState<Variant[]>([])
  const [variant, setVariant] = useState('CVC-7020-20-1L:unit:US-en')
  const [changeId, setChangeId] = useState('')
  const [lot, setLot] = useState('')
  const [expiry, setExpiry] = useState('')
  const [file, setFile] = useState<File>()
  const [result, setResult] = useState<UploadCheckResult>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : undefined), [file])
  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview)
  }, [preview])
  useEffect(() => {
    fetchVariants().then(setVariants).catch((e: unknown) => setError(String(e)))
  }, [])

  async function run() {
    if (!file || busy) return
    setBusy(true)
    setError('')
    setResult(undefined)
    try {
      setResult(
        await checkUpload({
          variantId: variant,
          file,
          changeId: changeId.trim() || undefined,
          lot: lot.trim() || undefined,
          expiry: expiry || undefined,
        }),
      )
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const elementKeys = new Set(result?.elements.map((e) => e.element_key))
  const otherFindings = result?.findings.filter(
    (f) => f.element_key === null || !elementKeys.has(f.element_key),
  )

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Compliance Check (upload)</h2>
        <p className="text-sm text-slate-500">
          For: anyone signed in · FR-45 · rule-based, advisory. Upload any label PDF and choose
          the variant it is for. Each element the approved rules require is looked for in the
          file; the GS1 barcode is decoded from the page image.
        </p>
      </div>

      <fieldset disabled={!me || busy} className="grid gap-3 rounded border border-slate-200 bg-white p-4 text-sm">
        {!me && <p className="text-amber-700">Sign in to check a file.</p>}
        <label className="grid gap-1">
          Label variant
          <select className="rounded border px-2 py-1" value={variant} onChange={(e) => { setVariant(e.target.value); setResult(undefined) }}>
            {(variants.length ? variants : [{ variant_id: variant } as Variant]).map((v) => (
              <option key={v.variant_id} value={v.variant_id}>{v.variant_id}</option>
            ))}
          </select>
        </label>
        <label className="grid gap-1">
          Check against a change (optional: change ID from Impact Workspace; blank = rules in effect today)
          <input className="rounded border px-2 py-1" value={changeId} placeholder="chg-…" onChange={(e) => { setChangeId(e.target.value); setResult(undefined) }} />
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid gap-1">
            Lot on the production record (optional)
            <input className="rounded border px-2 py-1" value={lot} maxLength={20} onChange={(e) => { setLot(e.target.value); setResult(undefined) }} />
          </label>
          <label className="grid gap-1">
            Expiry date on the production record (optional)
            <input className="rounded border px-2 py-1" type="date" value={expiry} onChange={(e) => { setExpiry(e.target.value); setResult(undefined) }} />
          </label>
        </div>
        <label className="grid gap-1">
          Label PDF (up to 8 MB; page 1 is checked)
          <input type="file" accept=".pdf,application/pdf" onChange={(e) => { setFile(e.target.files?.[0]); setResult(undefined) }} />
        </label>
        <div>
          <button type="button" className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50" disabled={!file || !me || busy} onClick={() => void run()}>
            {busy ? 'Checking…' : 'Check label'}
          </button>
        </div>
      </fieldset>

      {error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {result && (
        <div className="space-y-4">
          <div className={`rounded border p-3 text-sm ${VERDICT_STYLE[result.verdict]}`}>
            <p className="font-semibold">{VERDICT_TEXT[result.verdict]}</p>
            <p>
              {result.counts.blocking} blocking · {result.counts.review} review · {result.counts.info} info ·
              requirements as of {result.requirements_as_of}
              {result.change_id ? ` after change ${result.change_id}` : ' (in effect today)'} ·{' '}
              {result.context.sku} {result.context.pack_level} {result.context.market}-{result.context.language}
            </p>
          </div>

          <div className="grid min-w-0 gap-4 lg:grid-cols-[1fr_16rem]">
            <div className="min-w-0 overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b text-slate-500">
                  <th className="py-1 pr-2">Required element</th>
                  <th className="py-1 pr-2">Status</th>
                  <th className="py-1 pr-2">Expected</th>
                  <th className="py-1 pr-2">Printed instead</th>
                  <th className="py-1">Required by</th>
                </tr>
              </thead>
              <tbody>
                {result.elements.map((e) => (
                  <tr key={e.element_key} className="border-b align-top">
                    <td className="py-1 pr-2 font-mono text-xs">{e.element_key}{e.severity === 'review' ? ' (not a rule)' : ''}</td>
                    <td className={`py-1 pr-2 ${STATUS_STYLE[e.status]}`}>{e.status}</td>
                    <td className="py-1 pr-2 [overflow-wrap:anywhere]">{expectedText(e.kind, e.expected)}</td>
                    <td className="py-1 pr-2 [overflow-wrap:anywhere]">{show(e.actual)}</td>
                    <td className="py-1 text-xs text-slate-600">
                      {e.rules.length ? e.rules.map((r) => <div key={r.rule}>{r.rule}: {r.citation}</div>) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
            {preview && (
              <div className="text-xs text-slate-500">
                <p>Uploaded file (shown from your browser, not stored)</p>
                <iframe title="Uploaded label" src={preview} className="h-64 w-full rounded border" />
              </div>
            )}
          </div>

          <div>
            <h3 className="text-sm font-semibold text-slate-900">Findings</h3>
            <ul className="mt-1 space-y-1 text-sm">
              {result.findings.length === 0 && <li className="text-slate-500">None.</li>}
              {result.findings.map((f, i) => (
                <li key={`${f.check_id}-${f.element_key ?? ''}-${i}`}>
                  <span className={`font-mono text-xs ${SEVERITY_STYLE[f.severity]}`}>{f.severity.toUpperCase()} {f.check_id}</span>{' '}
                  {f.element_key && <span className="font-mono text-xs">[{f.element_key}]</span>} {f.message}
                  {(f.expected !== null || f.actual !== null) && (
                    <span className="text-xs text-slate-500"> · expected {show(f.expected) || '—'} · found {show(f.actual) || '—'}</span>
                  )}
                </li>
              ))}
            </ul>
            {otherFindings && otherFindings.length > 0 && (
              <p className="mt-1 text-xs text-slate-500">
                {otherFindings.length} finding(s) concern the file or content no rule requires.
              </p>
            )}
          </div>

          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-slate-600 md:grid-cols-3">
            <div><dt className="inline font-semibold">Pages: </dt><dd className="inline">{result.pages}</dd></div>
            <div><dt className="inline font-semibold">Text layer: </dt><dd className="inline">{result.text_layer ? 'yes' : 'no (no OCR: text UNKNOWN)'}</dd></div>
            <div><dt className="inline font-semibold">Symbols: </dt><dd className="inline">{result.symbol_mode === 'project' ? 'project schematic symbols, read from pixels' : 'not readable here: confirm by eye'}</dd></div>
            <div><dt className="inline font-semibold">Lot/expiry compared with: </dt><dd className="inline">{result.production_basis === 'supplied' ? 'the production record you entered' : 'the printed text only'}</dd></div>
            <div><dt className="inline font-semibold">Barcode: </dt><dd className="inline break-all">{result.decoded?.elements ? gs1(result.decoded.elements) : 'not decoded'}</dd></div>
            <div><dt className="inline font-semibold">File SHA-256: </dt><dd className="inline break-all font-mono">{result.file_sha256.slice(0, 23)}…</dd></div>
            <div><dt className="inline font-semibold">Checker: </dt><dd className="inline">{result.checker_version}</dd></div>
          </dl>
          <p className="text-xs text-slate-500">{result.notice}</p>
        </div>
      )}
    </section>
  )
}
