// Artwork comparison: approved vs revised label, PDF (FR-46, ADR-030; case study approach #4) or
// picture (FR-79, ADR-049). Descriptive and advisory: it lists text, barcode, layout and graphic
// changes. It never says whether a change is acceptable and cannot sign, approve or release
// anything. Uploaded files are not stored.
import { useEffect, useState } from 'react'
import { fetchVariants, type LabelSummary } from '../api/labels'
import {
  compareArtwork,
  fetchReleasedLabels,
  fetchSample,
  type ApprovedSource,
  type ArtworkComparison,
  type ChangeCategory,
} from '../api/compliance'
import { CompareSlider } from '../components/CompareSlider'
import { FileDrop } from '../components/FileDrop'
import { labelName } from '../components/label-state'
import { SampleFiles } from '../components/SampleFiles'
import { useSession } from '../components/session-context'
import { intoView } from '../components/into-view'

const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
const SAMPLE_VARIANT = 'CVC-7020-20-1L:unit:US-en'
const CATEGORIES: [ChangeCategory, string][] = [['text', 'text'], ['layout', 'position'], ['barcode', 'barcode'], ['graphic', 'graphic']]
const CODE_TEXT: Record<string, string> = {
  TEXT_ADDED: 'Text added',
  TEXT_REMOVED: 'Text removed',
  TEXT_CHANGED: 'Text changed',
  TEXT_MOVED: 'Text moved',
  BARCODE_MOVED: 'Barcode moved',
  BARCODE_CHANGED: 'Barcode changed',
  BARCODE_ADDED: 'Barcode added',
  BARCODE_UNREADABLE: 'Barcode not readable',
  GRAPHIC_CHANGED: 'Symbol or graphic changed',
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
const colour = (code: string) => CODE_COLOUR[code] ?? '#475569'
const png = (b64: string) => `data:image/png;base64,${b64}`

function headline(r: ArtworkComparison): { tone: string; title: string; text: string } {
  const n = r.changes.length
  if (n > 0) {
    const kinds = CATEGORIES.filter(([c]) => r.counts[c] > 0).map(([c, name]) => `${r.counts[c]} ${name}`)
    return { tone: 'bg-st-waiting text-[#1a0f00]', title: `${n} ${n === 1 ? 'difference' : 'differences'} found`, text: `${kinds.join(', ')}. A person decides whether each one is wanted.` }
  }
  if (r.verdict === 'NO_DIFFERENCES_FOUND')
    return { tone: 'bg-st-released text-[#02130d]', title: 'No differences found', text: 'Text, barcode, layout and graphics were compared.' }
  if (r.layout_compared && r.text_compared)
    return { tone: 'bg-st-drafting text-[#02101c]', title: 'No difference seen', text: 'A picture can hide very small changes: read the notes.' }
  return { tone: 'bg-st-waiting text-[#1a0f00]', title: 'Not completely compared', text: 'The notes say what could not be compared.' }
}

export function ArtworkCompare() {
  const { me } = useSession()
  const [mode, setMode] = useState<'upload' | 'revision'>('upload')
  const [released, setReleased] = useState<LabelSummary[]>([])
  const [names, setNames] = useState<Record<string, string>>({})
  const [revisionId, setRevisionId] = useState('')
  const [approvedFile, setApprovedFile] = useState<File>()
  const [revisedFile, setRevisedFile] = useState<File>()
  const [sample, setSample] = useState<string>()
  const [result, setResult] = useState<ArtworkComparison>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [hover, setHover] = useState<number | null>(null)
  const [view, setView] = useState<'slide' | 'side'>('slide')
  const [marks, setMarks] = useState(true)

  useEffect(() => {
    if (!me) return
    fetchReleasedLabels()
      .then((labels) => {
        setReleased(labels)
        setRevisionId((current) => current || labels[0]?.revision_id || '')
      })
      .catch((e: unknown) => setError(String(e)))
    fetchVariants()
      .then((all) => setNames(Object.fromEntries(all.map((v) => [v.variant_id, `${v.sku} · ${labelName(v)}`]))))
      .catch(() => undefined) // the IDs stay
  }, [me])

  async function run(load: () => Promise<[ApprovedSource, File]>, sampleId?: string) {
    if (busy) return
    setBusy(true)
    setError('')
    setResult(undefined)
    setHover(null)
    setSample(sampleId)
    try {
      setResult(await compareArtwork(...(await load())))
    } catch (e) {
      setError(String(e).replace('Error: ', ''))
    } finally {
      setBusy(false)
    }
  }
  const source = (file: File | undefined): ApprovedSource | null =>
    mode === 'revision' ? (revisionId ? { revisionId } : null) : file ? { file } : null
  /** Compares as soon as both sides are there. */
  const take = (approved: File | undefined, revised: File | undefined) => {
    setApprovedFile(approved)
    setRevisedFile(revised)
    setResult(undefined)
    setSample(undefined)
    const from = source(approved)
    if (from && revised) void run(() => Promise.resolve([from, revised]))
  }
  const pick = (id: string) =>
    void run(async () => {
      const [approved, revised] = await Promise.all([fetchSample('approved', SAMPLE_VARIANT), fetchSample(id, SAMPLE_VARIANT)])
      setMode('upload')
      setApprovedFile(approved)
      setRevisedFile(revised)
      return [{ file: approved }, revised]
    }, id)
  const switchTo = (next: typeof mode) => {
    setMode(next)
    setResult(undefined)
    setSample(undefined)
  }

  const off = !me || busy
  const ready = source(approvedFile)
  const top = result && headline(result)
  const slide = result?.layout_compared && view === 'slide'
  const tab = (on: boolean) => `rounded-md px-3 py-1.5 text-sm ${on ? 'bg-slate-200 font-semibold text-slate-900' : 'text-slate-600 hover:text-accent'}`
  return (
    <section className="space-y-5">
      <div>
        <h2>Artwork Compare</h2>
        <p className="mt-1 text-sm text-slate-600">
          Give the approved and the revised label, each as a PDF, a picture or a phone photo. Every change in text, barcode,
          position and graphics is marked. It says what differs, not whether a change is acceptable.
        </p>
      </div>

      <div className={`${PANEL} space-y-4`}>
        {!me && <p className="rounded-md bg-amber-50 px-3 py-2 text-amber-800">Sign in to compare files.</p>}
        <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Where the approved artwork comes from">
          <button type="button" disabled={off} aria-pressed={mode === 'upload'} className={tab(mode === 'upload')} onClick={() => switchTo('upload')}>Upload both files</button>
          <button type="button" disabled={off} aria-pressed={mode === 'revision'} className={tab(mode === 'revision')} onClick={() => switchTo('revision')}>Use a released VariantSafe label</button>
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          {mode === 'upload' ? (
            <FileDrop label="Approved label" file={approvedFile} disabled={off} onFile={(f) => take(f, revisedFile)} onProblem={setError} />
          ) : (
            <label className="block self-center text-sm">
              <span className="mb-1 block text-slate-600">Approved label</span>
              <select className="w-full rounded-md border border-slate-300 px-3 py-2" disabled={off} value={revisionId} onChange={(e) => { setRevisionId(e.target.value); setResult(undefined) }}>
                {released.length === 0 && <option value="">No label has been released yet</option>}
                {released.map((l) => (
                  <option key={l.revision_id} value={l.revision_id}>
                    {names[l.variant_id] ?? l.variant_id} · {l.status === 'RELEASED' ? 'released' : 'older release'} · {l.revision_id}
                  </option>
                ))}
              </select>
            </label>
          )}
          <FileDrop label="Revised label" file={revisedFile} disabled={off} onFile={(f) => take(approvedFile, f)} onProblem={setError} />
        </div>
        <SampleFiles use="compare" signedIn={!!me} disabled={off} active={sample} onPick={pick} />
        {revisedFile && ready && !result && !busy && (
          <button type="button" disabled={off} onClick={() => void run(() => Promise.resolve([ready, revisedFile]))} className="rounded-md bg-slate-900 px-5 py-2.5 font-semibold text-white disabled:opacity-50">
            Compare artwork
          </button>
        )}
      </div>

      {error && <div role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      {busy && (
        <div role="status" className="relative overflow-hidden rounded-lg border border-slate-200 bg-white px-5 py-4 text-slate-700">
          Laying the two labels over each other
          <span className="sweep absolute bottom-0 left-0 h-1 w-1/4 bg-accent" />
        </div>
      )}

      {result && top && (
        <div ref={intoView} className="scroll-mt-20 space-y-5">
          <div role="status" className={`rise flex flex-wrap items-baseline gap-x-4 gap-y-1 rounded-lg px-5 py-3 ${top.tone}`}>
            <span className="text-2xl font-bold [font-stretch:112%]">{top.title}</span>
            <span>{top.text}</span>
          </div>

          <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
            <div className="min-w-0">
              <div className="mb-2 flex flex-wrap items-center gap-1">
                {result.layout_compared && (
                  <>
                    <button type="button" aria-pressed={view === 'slide'} className={tab(view === 'slide')} onClick={() => setView('slide')}>Before and after</button>
                    <button type="button" aria-pressed={view === 'side'} className={tab(view === 'side')} onClick={() => setView('side')}>Next to each other</button>
                  </>
                )}
                {slide && result.changes.length > 0 && (
                  <label className="ml-auto flex items-center gap-2 text-sm text-slate-600">
                    <input type="checkbox" checked={marks} onChange={(e) => setMarks(e.target.checked)} /> Show marks
                  </label>
                )}
              </div>
              {slide ? (
                <>
                  <CompareSlider
                    key={result.revised_sha256}
                    before={png(result.approved_page_png_b64)}
                    after={png(result.revised_page_png_b64)}
                    pageMm={result.approved_page_mm}
                    changes={result.changes}
                    colour={colour}
                    hover={hover}
                    marks={marks}
                  />
                  <div className="mt-2 flex justify-between gap-4 text-sm text-slate-600">
                    <span>Approved</span>
                    <span>Revised{result.file_kinds[1] === 'picture' ? ' (your picture, straightened)' : ''}</span>
                  </div>
                </>
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  {([['Approved', result.approved_overlay_png_b64], ['Revised', result.revised_overlay_png_b64]] as const).map(([title, data]) => (
                    <figure key={title} className="min-w-0">
                      <img alt={`${title} artwork with the differences marked`} src={png(data)} className="w-full rounded-lg border border-slate-200 bg-paper" />
                      <figcaption className="mt-2 text-sm text-slate-600">{title}</figcaption>
                    </figure>
                  ))}
                </div>
              )}
            </div>

            <div className={`${PANEL} min-w-0 self-start`}>
              {result.changes.length === 0 ? (
                <p className="text-slate-700">No change to list.</p>
              ) : (
                <ol className="divide-y divide-slate-100">
                  {result.changes.map((c, i) => (
                    <li key={`${c.code}-${i}`} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
                      <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-sm font-bold text-paper" style={{ background: colour(c.code) }}>{i + 1}</span>
                      <span className="min-w-0 [overflow-wrap:anywhere]">
                        <span className="block font-semibold text-slate-900">{CODE_TEXT[c.code] ?? c.code}{c.shift_mm !== null ? `, ${c.shift_mm} mm` : ''}</span>
                        {c.approved !== null && c.approved === c.revised ? (
                          <span className="block text-sm text-slate-600">{c.approved}</span>
                        ) : (
                          <>
                            {c.approved !== null && <span className="block text-sm text-slate-500 line-through">{c.approved}</span>}
                            {c.revised !== null && <span className="block text-sm text-slate-900">{c.revised}</span>}
                          </>
                        )}
                        {(c.category === 'barcode' || (c.approved === null && c.revised === null && c.shift_mm === null)) && <span className="block text-sm text-slate-600">{c.message}</span>}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </div>

          {result.notes.length > 0 && (
            <ul className="space-y-1 rounded-lg border border-amber-200 bg-amber-50 px-5 py-3 text-sm text-amber-900">
              {result.notes.map((n) => <li key={n.code}>{n.message.charAt(0).toUpperCase() + n.message.slice(1)}.</li>)}
            </ul>
          )}

          <details className="text-sm text-slate-600">
            <summary className="cursor-pointer hover:text-accent">Files and method</summary>
            <dl className="mt-2 grid gap-x-6 gap-y-1 md:grid-cols-2">
              <div><dt className="inline font-semibold">Approved: </dt><dd className="inline">{result.approved_source.kind === 'revision' ? `released label ${result.approved_source.revision_id}` : 'uploaded file'}, {result.approved_page_mm.join(' x ')} mm, <span className="font-mono text-xs break-all">{result.approved_sha256}</span></dd></div>
              <div><dt className="inline font-semibold">Revised: </dt><dd className="inline">uploaded file, {result.revised_page_mm.join(' x ')} mm, <span className="font-mono text-xs break-all">{result.revised_sha256}</span></dd></div>
              <div><dt className="inline font-semibold">A move is listed from: </dt><dd className="inline">{result.move_tolerance_mm} mm</dd></div>
              <div><dt className="inline font-semibold">Comparer: </dt><dd className="inline">{result.comparer_version}</dd></div>
            </dl>
          </details>
          <p className="text-xs text-slate-500">{result.notice}</p>
        </div>
      )}
    </section>
  )
}
