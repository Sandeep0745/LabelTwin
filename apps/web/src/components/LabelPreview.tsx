// One label, large: its artwork (or the redline against the label it replaces), state and next actions.
import { useEffect, useState } from 'react'
import { artworkUrl, fetchPrinted, redlineUrl, type Printed } from '../api/labels'
import { StateTag } from './LabelMap'
import { labelName, type MapLabel } from './label-state'

const LINK = 'rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-900 hover:border-accent hover:text-accent'

export function LabelPreview({ label }: { label: MapLabel }) {
  const [missing, setMissing] = useState(false)
  const [redline, setRedline] = useState(false)
  const [printed, setPrinted] = useState<Printed>({})
  const rev = label.revisionId
  useEffect(() => {
    if (!rev || !redline) return
    let active = true
    fetchPrinted(rev).then((p) => { if (active) setPrinted(p) }).catch(() => undefined)
    return () => { active = false }
  }, [rev, redline])
  const values = redline ? Object.values(printed).flatMap((fields) => Object.entries(fields)).filter(([, [a, b]]) => a !== null && b !== null) : []
  return (
    <div className="flex flex-col rounded-lg border border-slate-100 bg-white p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold text-slate-900">{labelName(label)}</h3>
        <span className="font-mono text-xs text-slate-500">{label.sku}</span>
      </div>
      <div className="mt-3 flex flex-1 items-center justify-center rounded-md bg-slate-50 p-4">
        {rev && !missing ? (
          <img
            key={String(redline)}
            src={redline ? redlineUrl(rev) : artworkUrl(rev)}
            alt={redline ? `What changed on ${label.variant_id}` : `Label artwork for ${label.variant_id}`}
            onError={() => setMissing(true)}
            className="rise w-full max-w-xl rounded-sm bg-paper shadow-2xl shadow-black/50"
          />
        ) : (
          <p className="max-w-[34ch] py-16 text-center text-sm text-slate-600">
            {rev ? 'There is no picture for this draft.' : 'This label is in effect as approved data. Draft it to see its artwork.'}
          </p>
        )}
      </div>
      {values.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm">
          {values.map(([what, [before, after]]) => (
            <li key={what} className="flex flex-wrap items-baseline gap-x-2">
              <span className="text-slate-600">{what}</span>
              <span className="text-slate-500 line-through">{before}</span>
              <span className="font-semibold text-slate-900">{after}</span>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <StateTag state={label.state} />
        <div className="flex flex-wrap gap-2">
          {rev ? (
            <>
              <button type="button" aria-pressed={redline} className={LINK} onClick={() => { setMissing(false); setRedline(!redline) }}>
                {redline ? 'Show the label' : 'Show what changed'}
              </button>
              <a className={LINK} href={`#studio?rev=${encodeURIComponent(rev)}`}>Open in studio</a>
              <a className={LINK} href={`#scan?rev=${encodeURIComponent(rev)}`}>Check with the camera</a>
              <a className={LINK} href={`#review?rev=${encodeURIComponent(rev)}`}>Review and sign</a>
            </>
          ) : (
            <a className={LINK} href={`#studio?variant=${encodeURIComponent(label.variant_id)}`}>Draft this label</a>
          )}
        </div>
      </div>
    </div>
  )
}
