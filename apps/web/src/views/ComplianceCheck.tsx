// Compliance check of an uploaded label: PDF (FR-45, ADR-029) or picture (FR-79, ADR-049). Rule-based
// and advisory: it shows which required elements were found, missing, different or could not be
// read, with the rule behind each one. It never signs, approves or releases anything, and the file
// is not stored.
import { useEffect, useState } from 'react'
import { fetchVariants, type Variant } from '../api/labels'
import { checkUpload, fetchSample, type CheckFinding, type UploadCheckResult } from '../api/compliance'
import { STATUS } from '../components/check-status'
import { FileDrop } from '../components/FileDrop'
import { labelName } from '../components/label-state'
import { PageMarks } from '../components/PageMarks'
import { SampleFiles } from '../components/SampleFiles'
import { elementName } from '../components/scan-verdict'
import { useSession } from '../components/session-context'
import { intoView } from '../components/into-view'

const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
const FIELD = 'w-full rounded-md border border-slate-300 px-3 py-2'
const VERDICT: Record<UploadCheckResult['verdict'], { tone: string; title: string }> = {
  BLOCKED: { tone: 'bg-st-blocked text-[#1c0508]', title: 'Blocked' },
  REVIEW_REQUIRED: { tone: 'bg-st-waiting text-[#1a0f00]', title: 'A person must review this' },
  SELECTED_CHECKS_PASSED: { tone: 'bg-st-released text-[#02130d]', title: 'Selected checks passed' },
}
const SEVERITY: Record<CheckFinding['severity'], { text: string; style: string }> = {
  blocking: { text: 'Blocking', style: 'text-red-700' },
  review: { text: 'Review', style: 'text-amber-700' },
  info: { text: 'Info', style: 'text-slate-500' },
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
const printed = (v: unknown): string =>
  v !== null && typeof v === 'object' ? gs1(v as Record<string, string>) : show(v)

const expectedText = (kind: string, v: unknown): string => {
  if (kind !== 'barcode' || v === null || typeof v !== 'object') return show(v)
  const udi = v as { '01'?: string; requires?: string[] }
  const extra = (udi.requires ?? []).map((ai) => ` + ${AI_NAME[ai] ?? 'AI'} (${ai})`).join('')
  return `GS1 DataMatrix: GTIN (01)${udi['01'] ?? '?'}${extra}`
}

function summary(r: UploadCheckResult): string {
  const total = r.elements.length
  const found = r.elements.filter((e) => e.status === 'FOUND').length
  const wrong = r.elements.filter((e) => STATUS[e.status].bad).length
  const open = total - found - wrong
  const parts = [`${found} of ${total} required elements found`]
  if (wrong) parts.push(`${wrong} missing or different`)
  if (open) parts.push(`${open} to confirm by eye`)
  if (r.verdict === 'SELECTED_CHECKS_PASSED') return `${parts.join(', ')}. This is not a compliance determination.`
  return `${parts.join(', ')}.${r.file_kind === 'picture' ? ' A picture never passes by itself.' : ''}`
}

export function ComplianceCheck() {
  const { me } = useSession()
  const [variants, setVariants] = useState<Variant[]>([])
  const [variant, setVariant] = useState('CVC-7020-20-1L:unit:US-en')
  const [changeId, setChangeId] = useState('')
  const [lot, setLot] = useState('')
  const [expiry, setExpiry] = useState('')
  const [file, setFile] = useState<File>()
  const [sample, setSample] = useState<string>()
  const [result, setResult] = useState<UploadCheckResult>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [hover, setHover] = useState<string | null>(null)
  useEffect(() => {
    fetchVariants().then(setVariants).catch((e: unknown) => setError(String(e)))
  }, [])

  const change = (set: (v: string) => void, value: string) => {
    set(value)
    setResult(undefined)
  }

  /** `load` gives the file: the one the user dropped, or a sample from the API. */
  async function run(load: () => Promise<File> | File, sampleId?: string) {
    if (busy) return
    setBusy(true)
    setError('')
    setResult(undefined)
    setHover(null)
    setSample(sampleId)
    try {
      const f = await load()
      setFile(f)
      setResult(
        await checkUpload({
          variantId: variant,
          file: f,
          changeId: changeId.trim() || undefined,
          lot: lot.trim() || undefined,
          expiry: expiry || undefined,
        }),
      )
    } catch (e) {
      setError(String(e).replace('Error: ', ''))
    } finally {
      setBusy(false)
    }
  }

  const off = !me || busy
  return (
    <section className="space-y-5">
      <div>
        <h2>Compliance Check</h2>
        <p className="mt-1 text-sm text-slate-600">
          Upload a label as a PDF, a picture or a phone photo. Every element the approved rules require is looked for, and
          the barcode is read. Fixed rules, no AI; advisory.
        </p>
      </div>

      <div className={`${PANEL} space-y-4`}>
        {!me && <p className="rounded-md bg-amber-50 px-3 py-2 text-amber-800">Sign in to check a file.</p>}
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="space-y-3 text-sm">
            <label className="block">
              <span className="mb-1 block text-slate-600">Which label should it be?</span>
              <select className={FIELD} disabled={off} value={variant} onChange={(e) => change(setVariant, e.target.value)}>
                {variants.length === 0 && <option value={variant}>{variant}</option>}
                {variants.map((v) => (
                  <option key={v.variant_id} value={v.variant_id}>{v.sku} · {labelName(v)}</option>
                ))}
              </select>
            </label>
            <details>
              <summary className="cursor-pointer text-slate-600 hover:text-accent">Lot, use-by date or a planned change (optional)</summary>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1 block text-slate-600">Lot on the production record</span>
                  <input className={FIELD} disabled={off} value={lot} maxLength={20} onChange={(e) => change(setLot, e.target.value)} />
                </label>
                <label className="block">
                  <span className="mb-1 block text-slate-600">Use-by date on the production record</span>
                  <input className={FIELD} disabled={off} type="date" value={expiry} onChange={(e) => change(setExpiry, e.target.value)} />
                </label>
                <label className="block sm:col-span-2">
                  <span className="mb-1 block text-slate-600">Rules after this change (ID from Impact Workspace; empty = today)</span>
                  <input className={FIELD} disabled={off} value={changeId} placeholder="chg-" onChange={(e) => change(setChangeId, e.target.value)} />
                </label>
              </div>
            </details>
          </div>
          <FileDrop label={file ? 'Check another file' : 'Label to check'} file={file} disabled={off} onFile={(f) => void run(() => f)} onProblem={setError} />
        </div>
        <SampleFiles use="check" signedIn={!!me} disabled={off} active={sample} onPick={(id) => void run(() => fetchSample(id, variant), id)} />
        {file && !result && !busy && (
          <button type="button" disabled={off} onClick={() => void run(() => (sample ? fetchSample(sample, variant) : file), sample)} className="rounded-md bg-slate-900 px-5 py-2.5 font-semibold text-white disabled:opacity-50">
            Check label
          </button>
        )}
      </div>

      {error && <div role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      {busy && (
        <div role="status" className="relative overflow-hidden rounded-lg border border-slate-200 bg-white px-5 py-4 text-slate-700">
          Reading the file and looking for every required element
          <span className="sweep absolute bottom-0 left-0 h-1 w-1/4 bg-accent" />
        </div>
      )}

      {result && (
        <div ref={intoView} className="scroll-mt-20 space-y-5">
          <div role="status" className={`rise flex flex-wrap items-baseline gap-x-4 gap-y-1 rounded-lg px-5 py-3 ${VERDICT[result.verdict].tone}`}>
            <span className="text-2xl font-bold [font-stretch:112%]">{VERDICT[result.verdict].title}</span>
            <span>{summary(result)}</span>
          </div>

          <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <figure className="min-w-0">
              <PageMarks key={result.file_sha256} result={result} hover={hover} />
              <figcaption className="mt-2 text-sm text-slate-600">
                {result.marks.length === 0
                  ? 'This file has another layout than the required label, so the elements are not marked in it.'
                  : result.file_kind === 'picture'
                    ? 'Your picture, straightened. Each box is the place where the element belongs.'
                    : 'Page 1 of your file. Each box is the place where the element belongs.'}
              </figcaption>
            </figure>
            <ul className={`${PANEL} min-w-0 self-start divide-y divide-slate-100`}>
              {result.elements.map((e) => {
                const s = STATUS[e.status]
                const open = s.bad || e.status === 'UNKNOWN'
                return (
                  <li key={e.element_key} onMouseEnter={() => setHover(e.element_key)} onMouseLeave={() => setHover(null)} className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
                    <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full" style={{ background: s.color }}>
                      <svg viewBox="0 0 16 16" className="h-4 w-4" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={s.icon} /></svg>
                    </span>
                    <span className="min-w-0">
                      <span className="block font-semibold text-slate-900">{elementName(e.element_key)}</span>
                      <span className={`block text-sm ${open ? 'text-slate-900' : 'text-slate-600'}`}>{s.text}</span>
                      {s.bad && show(e.actual) && <span className="block text-sm [overflow-wrap:anywhere] text-slate-600">Printed: {printed(e.actual)}</span>}
                      {open && e.rules[0] && <span className="block text-sm text-slate-500">{e.rules[0].citation}</span>}
                    </span>
                  </li>
                )
              })}
            </ul>
          </div>

          <details className={PANEL}>
            <summary className="cursor-pointer font-semibold text-slate-900">Expected text, rules and all findings</summary>
            <div className="mt-4 min-w-0 overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b text-slate-500">
                    <th className="py-1.5 pr-3 font-medium">Required element</th>
                    <th className="py-1.5 pr-3 font-medium">Expected</th>
                    <th className="py-1.5 font-medium">Required by</th>
                  </tr>
                </thead>
                <tbody>
                  {result.elements.map((e) => (
                    <tr key={e.element_key} className="border-b align-top">
                      <td className="py-1.5 pr-3 text-slate-900">{elementName(e.element_key)}{e.severity === 'review' ? ' (not a rule)' : ''}</td>
                      <td className="py-1.5 pr-3 [overflow-wrap:anywhere]">{expectedText(e.kind, e.expected)}</td>
                      <td className="py-1.5 text-slate-600">
                        {e.rules.length ? e.rules.map((r) => <div key={r.rule}>{r.citation} <span className="font-mono text-xs text-slate-500">{r.rule}</span></div>) : 'No rule'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <h3 className="mt-5 mb-2 font-semibold text-slate-900">Findings</h3>
            <ul className="space-y-1.5 text-sm">
              {result.findings.length === 0 && <li className="text-slate-500">None.</li>}
              {result.findings.map((f, i) => (
                <li key={`${f.check_id}-${f.element_key ?? ''}-${i}`}>
                  <span className={`font-semibold ${SEVERITY[f.severity].style}`}>{SEVERITY[f.severity].text}</span>{' '}
                  {f.element_key && <span className="text-slate-900">{elementName(f.element_key)}: </span>}{f.message}
                  {(f.expected !== null || f.actual !== null) && (
                    <span className="text-slate-500"> (expected {show(f.expected) || 'nothing'}, found {show(f.actual) || 'nothing'})</span>
                  )}{' '}
                  <span className="font-mono text-xs text-slate-500">{f.check_id}</span>
                </li>
              ))}
            </ul>
            <dl className="mt-5 grid gap-x-6 gap-y-1 text-sm text-slate-600 md:grid-cols-2">
              <div><dt className="inline font-semibold">Rules: </dt><dd className="inline">{result.change_id ? `after change ${result.change_id}, ` : ''}as of {result.requirements_as_of}</dd></div>
              <div><dt className="inline font-semibold">Text: </dt><dd className="inline">{result.text_layer ? 'from the PDF' : 'read from the picture (OCR)'}</dd></div>
              <div><dt className="inline font-semibold">Barcode: </dt><dd className="inline break-all">{result.decoded?.elements ? gs1(result.decoded.elements) : 'not decoded'}</dd></div>
              <div><dt className="inline font-semibold">Lot and use-by date compared with: </dt><dd className="inline">{result.production_basis === 'supplied' ? 'the production record you entered' : 'the printed text only'}</dd></div>
              <div><dt className="inline font-semibold">File: </dt><dd className="inline font-mono text-xs break-all">{result.file_sha256}</dd></div>
              <div><dt className="inline font-semibold">Checker: </dt><dd className="inline">{result.checker_version}</dd></div>
            </dl>
          </details>
          <p className="text-xs text-slate-500">{result.notice}</p>
        </div>
      )}
    </section>
  )
}
