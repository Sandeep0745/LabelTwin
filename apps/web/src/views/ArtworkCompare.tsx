// Artwork comparison: approved vs revised label PDF (FR-46, ADR-030; case study approach #4).
// Descriptive and advisory: it lists text changes, barcode changes, layout shifts and graphic
// changes, drawn on both pages. It never says whether a change is acceptable and cannot sign,
// approve or release anything. Uploaded files are not stored.
import { useEffect, useState } from 'react'
import type { LabelSummary } from '../api/labels'
import {
  compareArtwork,
  fetchReleasedLabels,
  type ArtworkComparison,
  type ChangeCategory,
} from '../api/compliance'
import { useSession } from '../components/session-context'

const VERDICT_STYLE: Record<ArtworkComparison['verdict'], string> = {
  DIFFERENCES_FOUND: 'bg-amber-100 text-amber-900 border-amber-300',
  INCOMPLETE: 'bg-amber-100 text-amber-900 border-amber-300',
  NO_DIFFERENCES_FOUND: 'bg-emerald-100 text-emerald-800 border-emerald-300',
}
const VERDICT_TEXT: Record<ArtworkComparison['verdict'], string> = {
  DIFFERENCES_FOUND: 'Differences found: review each one',
  INCOMPLETE: 'No differences found in what could be compared, but the comparison is incomplete (see notes)',
  NO_DIFFERENCES_FOUND: 'No differences found (text, barcode, layout and graphics compared)',
}
const CATEGORY_TEXT: Record<ChangeCategory, string> = {
  text: 'Text',
  layout: 'Layout shift',
  barcode: 'Barcode',
  graphic: 'Graphic',
}
// Same colours as the overlay boxes (packages/labeltwin/verification/artwork_compare.py).
const CODE_COLOUR: Record<string, string> = {
  TEXT_ADDED: '#16a34a',
  TEXT_REMOVED: '#b91c1c',
  TEXT_CHANGED: '#ea580c',
  TEXT_MOVED: '#2563eb',
  BARCODE_MOVED: '#2563eb',
  BARCODE_CHANGED: '#9333ea',
  BARCODE_ADDED: '#9333ea',
  BARCODE_UNREADABLE: '#9333ea',
  GRAPHIC_CHANGED: '#db2777',
}
const LEGEND: [string, string][] = [
  ['TEXT_ADDED', 'added'],
  ['TEXT_REMOVED', 'removed'],
  ['TEXT_CHANGED', 'changed'],
  ['TEXT_MOVED', 'moved'],
  ['BARCODE_CHANGED', 'barcode'],
  ['GRAPHIC_CHANGED', 'graphic'],
]

export function ArtworkCompare() {
  const { me } = useSession()
  const [mode, setMode] = useState<'upload' | 'revision'>('upload')
  const [released, setReleased] = useState<LabelSummary[]>([])
  const [revisionId, setRevisionId] = useState('')
  const [approvedFile, setApprovedFile] = useState<File>()
  const [revisedFile, setRevisedFile] = useState<File>()
  const [result, setResult] = useState<ArtworkComparison>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!me) return
    fetchReleasedLabels()
      .then((labels) => {
        setReleased(labels)
        setRevisionId((current) => current || labels[0]?.revision_id || '')
      })
      .catch((e: unknown) => setError(String(e)))
  }, [me])

  const ready = !!revisedFile && (mode === 'upload' ? !!approvedFile : !!revisionId)

  async function run() {
    if (!revisedFile || !ready || busy) return
    setBusy(true)
    setError('')
    setResult(undefined)
    try {
      const approved = mode === 'upload' && approvedFile ? { file: approvedFile } : { revisionId }
      setResult(await compareArtwork(approved, revisedFile))
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const reset = () => setResult(undefined)

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Artwork Compare</h2>
        <p className="text-sm text-slate-500">
          For: anyone signed in · FR-46 · rule-based, advisory. Compare approved and revised
          artwork: text changes, barcode changes, layout shifts over {result?.move_tolerance_mm ?? 0.5} mm
          and graphic changes, highlighted on both pages. It says what differs, not whether a change
          is acceptable.
        </p>
      </div>

      <fieldset disabled={!me || busy} className="grid gap-3 rounded border border-slate-200 bg-white p-4 text-sm">
        {!me && <p className="text-amber-700">Sign in to compare files.</p>}
        <div className="flex flex-wrap gap-4">
          <span className="font-medium">Approved artwork:</span>
          <label className="flex items-center gap-1">
            <input type="radio" checked={mode === 'upload'} onChange={() => { setMode('upload'); setApprovedFile(undefined); reset() }} />
            upload a PDF
          </label>
          <label className="flex items-center gap-1">
            <input type="radio" checked={mode === 'revision'} onChange={() => { setMode('revision'); reset() }} />
            a released VariantSafe revision
          </label>
        </div>
        {mode === 'upload' ? (
          <label className="grid gap-1">
            Approved label PDF (up to 8 MB; page 1 is compared)
            <input type="file" accept=".pdf,application/pdf" onChange={(e) => { setApprovedFile(e.target.files?.[0]); reset() }} />
          </label>
        ) : (
          <label className="grid gap-1">
            Released revision
            <select className="rounded border px-2 py-1" value={revisionId} onChange={(e) => { setRevisionId(e.target.value); reset() }}>
              {released.length === 0 && <option value="">No released VariantSafe artwork yet</option>}
              {released.map((l) => (
                <option key={l.revision_id} value={l.revision_id}>
                  {l.variant_id} · {l.revision_id} · {l.status}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="grid gap-1">
          Revised label PDF (up to 8 MB; page 1 is compared)
          <input type="file" accept=".pdf,application/pdf" onChange={(e) => { setRevisedFile(e.target.files?.[0]); reset() }} />
        </label>
        <div>
          <button type="button" className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50" disabled={!ready || !me || busy} onClick={() => void run()}>
            {busy ? 'Comparing…' : 'Compare artwork'}
          </button>
        </div>
      </fieldset>

      {error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {result && (
        <div className="space-y-4">
          <div className={`rounded border p-3 text-sm ${VERDICT_STYLE[result.verdict]}`}>
            <p className="font-semibold">{VERDICT_TEXT[result.verdict]}</p>
            <p>
              {result.counts.text} text · {result.counts.layout} layout · {result.counts.barcode} barcode ·{' '}
              {result.counts.graphic} graphic · approved ={' '}
              {result.approved_source.kind === 'revision' ? `revision ${result.approved_source.revision_id}` : 'uploaded file'}
            </p>
          </div>

          {result.notes.length > 0 && (
            <ul className="space-y-1 rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              {result.notes.map((n) => (
                <li key={n.code}><span className="font-mono text-xs">{n.code}</span> {n.message}</li>
              ))}
            </ul>
          )}

          <div className="flex flex-wrap gap-3 text-xs text-slate-600">
            {LEGEND.map(([code, label]) => (
              <span key={code} className="flex items-center gap-1">
                <span className="inline-block h-3 w-3 rounded-sm border-2" style={{ borderColor: CODE_COLOUR[code] }} />
                {label}
              </span>
            ))}
            <span>Numbers on the pages match the list below.</span>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {(
              [
                ['Approved', result.approved_overlay_png_b64, result.approved_page_mm],
                ['Revised', result.revised_overlay_png_b64, result.revised_page_mm],
              ] as const
            ).map(([title, png, size]) => (
              <figure key={title} className="min-w-0">
                <figcaption className="mb-1 text-xs text-slate-500">{title} ({size[0]} x {size[1]} mm)</figcaption>
                <img alt={`${title} artwork with differences highlighted`} src={`data:image/png;base64,${png}`} className="w-full rounded border" />
              </figure>
            ))}
          </div>

          <div className="min-w-0 overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b text-slate-500">
                  <th className="py-1 pr-2">#</th>
                  <th className="py-1 pr-2">Kind</th>
                  <th className="py-1 pr-2">What</th>
                  <th className="py-1 pr-2">Approved</th>
                  <th className="py-1">Revised</th>
                </tr>
              </thead>
              <tbody>
                {result.changes.length === 0 && (
                  <tr><td colSpan={5} className="py-2 text-slate-500">No differences.</td></tr>
                )}
                {result.changes.map((c, i) => (
                  <tr key={`${c.code}-${i}`} className="border-b align-top">
                    <td className="py-1 pr-2 font-semibold" style={{ color: CODE_COLOUR[c.code] }}>{i + 1}</td>
                    <td className="py-1 pr-2">{CATEGORY_TEXT[c.category]}<div className="font-mono text-xs text-slate-500">{c.code}</div></td>
                    <td className="py-1 pr-2">{c.message}</td>
                    <td className="py-1 pr-2 [overflow-wrap:anywhere]">{c.approved ?? '—'}</td>
                    <td className="py-1 [overflow-wrap:anywhere]">{c.revised ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-xs text-slate-600 md:grid-cols-2">
            <div><dt className="inline font-semibold">Approved SHA-256: </dt><dd className="inline break-all font-mono">{result.approved_sha256.slice(0, 23)}…</dd></div>
            <div><dt className="inline font-semibold">Revised SHA-256: </dt><dd className="inline break-all font-mono">{result.revised_sha256.slice(0, 23)}…</dd></div>
            <div><dt className="inline font-semibold">Text compared: </dt><dd className="inline">{result.text_compared ? 'yes, word by word' : 'no (no text layer; no OCR)'}</dd></div>
            <div><dt className="inline font-semibold">Positions and graphics compared: </dt><dd className="inline">{result.layout_compared ? 'yes' : 'no (pages differ in size)'}</dd></div>
            <div><dt className="inline font-semibold">Comparer: </dt><dd className="inline">{result.comparer_version}</dd></div>
          </dl>
          <p className="text-xs text-slate-500">{result.notice}</p>
        </div>
      )}
    </section>
  )
}
