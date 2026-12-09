// "Why am I here?": click a part of the label and follow it back to the rule, the law text and the product data.
import { useEffect, useState, type ReactNode } from 'react'
import { fetchTrace, type Trace } from '../api/governance'
import { artworkUrl, type LabelDetail } from '../api/labels'
import { Fingerprint } from './Fingerprint'
import { elementName } from './scan-verdict'

const PREVIEW_DPI = 300 // of the artwork picture, packages/labeltwin/authoring/render.py; boxes are in points
const show = (v: unknown) => (typeof v === 'string' ? v : JSON.stringify(v))

function Hop({ title, children, last = false, i }: { title: string; children: ReactNode; last?: boolean; i: number }) {
  return (
    <li className="rise relative pb-4 pl-7" style={{ animationDelay: `${i * 110}ms` }}>
      <span aria-hidden="true" className="absolute top-1.5 left-0 h-3 w-3 rounded-full border-2 border-accent bg-ground" />
      {!last && <span aria-hidden="true" className="absolute top-5 bottom-0 left-[5px] w-0.5 bg-slate-300" />}
      <p className="text-xs text-slate-600">{title}</p>
      <div className="text-sm text-slate-900">{children}</div>
    </li>
  )
}

function Path({ t }: { t: Trace }) {
  const hops: { title: string; body: ReactNode }[] = [
    {
      title: 'On the label',
      body: <>
        <b>{elementName(t.element.key)}</b>{t.element.printed_text && <>: “{t.element.printed_text}”</>}
        {t.element.phrase && <span className="block text-xs text-slate-600">Wording {t.element.phrase.key}: {t.element.phrase.status === 'APPROVED_FOR_DEMO' ? 'approved for the demo' : t.element.phrase.status}</span>}
      </>,
    },
    t.obligation
      ? { title: 'Is it required?', body: <>Yes, {t.obligation.severity === 'blocking' ? 'the label is blocked without it' : `severity ${t.obligation.severity}`}</> }
      : { title: 'Is it required?', body: <>No rule asks for it. Approved extra: <span className="font-mono text-xs">{t.non_obligation_exception ?? 'none'}</span></> },
    ...t.rules.map((r) => ({
      title: 'Required by',
      body: <>
        <b>{r.title ?? r.rule}</b>
        <span className="block font-mono text-xs text-slate-600">{r.rule}</span>
        {r.source ? (
          <span className="mt-1 block text-slate-800">
            {r.source.url ? <a href={r.source.url} target="_blank" rel="noreferrer" className="text-accent underline">{r.source.exact_clause ?? r.citation}</a> : (r.source.exact_clause ?? r.citation)}
            <span className="block text-xs text-slate-600">
              {r.source.verified ? `Law text checked by ${r.source.verified_by ?? 'unknown'}` : 'Law text not checked'}{r.review && `. Rule review: ${r.review.reviewer_kind.replaceAll('_', ' ')}`}
            </span>
          </span>
        ) : <span className="block">{r.citation}</span>}
      </>,
    })),
    ...(t.facts.length ? [{ title: 'Because the product data says', body: <>{t.facts.map((f) => <span key={f.key} className="block">{elementName(f.key)}: <b>{show(f.value)}</b></span>)}</> }] : []),
    { title: 'Printed because of change', body: t.eco ? <>{t.eco.eco_id} ({t.eco.status.toLowerCase()})</> : <>No change request</> },
  ]
  return (
    <>
      <ol>{hops.map((h, i) => <Hop key={i} i={i} title={h.title} last={i === hops.length - 1}>{h.body}</Hop>)}</ol>
      {t.missing_links.length > 0 && <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-900">Missing links: {t.missing_links.join('; ')}</p>}
    </>
  )
}

export function ElementTrace({ detail }: { detail: LabelDetail }) {
  const [size, setSize] = useState<[number, number] | null>(null)
  const [key, setKey] = useState(() => (detail.elements.find((e) => e.justified_by.length > 0) ?? detail.elements[0])?.key ?? null)
  const [hover, setHover] = useState<string | null>(null)
  const [trace, setTrace] = useState<Trace | null>(null)
  const [error, setError] = useState('')
  const rev = detail.revision_id
  useEffect(() => {
    if (!key) return
    let active = true
    fetchTrace(rev, key)
      .then((t) => { if (active) { setTrace(t); setError('') } })
      .catch((e: unknown) => { if (active) setError(String(e).replace('Error: ', '')) })
    return () => { active = false }
  }, [rev, key, detail.status]) // a new signature changes the missing links
  return (
    <div className="space-y-4">
      {detail.artifact_hash ? (
        <div className={`rounded-lg border p-4 ${detail.status === 'RELEASED' ? 'border-st-released bg-emerald-50' : 'border-slate-100 bg-white'}`}>
          <div className="relative overflow-hidden rounded-sm bg-paper shadow-2xl shadow-black/50">
            <img
              src={artworkUrl(detail.revision_id)} alt={`Artwork ${detail.revision_id}`} className="block w-full"
              onLoad={(e) => setSize([(e.currentTarget.naturalWidth * 72) / PREVIEW_DPI, (e.currentTarget.naturalHeight * 72) / PREVIEW_DPI])}
            />
            {size && detail.elements.map((el) => {
              if (!el.bbox) return null
              const [x0 = 0, y0 = 0, x1 = 0, y1 = 0] = el.bbox
              const on = key === el.key || hover === el.key
              return (
                <button
                  key={el.key} type="button" tabIndex={-1} aria-hidden="true" title={elementName(el.key)}
                  onClick={() => setKey(el.key)} onMouseEnter={() => setHover(el.key)} onMouseLeave={() => setHover(null)}
                  className="absolute rounded-xs transition-colors"
                  style={{
                    left: `${((x0 - 2) / size[0]) * 100}%`, top: `${((y0 - 1) / size[1]) * 100}%`, width: `${((x1 - x0 + 4) / size[0]) * 100}%`, height: `${((y1 - y0 + 2) / size[1]) * 100}%`,
                    border: `2px solid ${on ? 'oklch(0.6 0.13 210)' : 'transparent'}`, background: on ? 'oklch(0.84 0.105 200 / 0.28)' : 'transparent',
                  }}
                />
              )
            })}
          </div>
          <div className="mt-4 flex items-center gap-4">
            <Fingerprint hash={detail.artifact_hash} size={64} />
            <p className="text-sm text-slate-700"><b className="block text-slate-900">Fingerprint of this file</b>Change one dot on the label and the pattern changes. Both signatures must show the same one.</p>
          </div>
        </div>
      ) : <p className="rounded-lg border border-slate-100 bg-white p-5 text-sm text-slate-600">There is no artwork for this label. {detail.blocked_reason}</p>}
      <section className="rounded-lg border border-slate-100 bg-white p-5">
        <h3 className="font-semibold text-slate-900">“Why am I here?”</h3>
        <p className="text-xs text-slate-600">Click a part of the label to see what put it there.</p>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {detail.elements.map((el) => (
            <button
              key={el.key} type="button" aria-pressed={key === el.key} onClick={() => setKey(el.key)} onMouseEnter={() => setHover(el.key)} onMouseLeave={() => setHover(null)}
              className={`rounded-full border px-3 py-1 text-xs ${key === el.key ? 'border-accent bg-accent font-semibold text-accent-ink' : 'border-slate-300 text-slate-700 hover:border-accent hover:text-accent'}`}
            >
              {elementName(el.key)}
            </button>
          ))}
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
        {trace && !error && <div className="mt-4"><Path key={trace.element.key} t={trace} /></div>}
      </section>
    </div>
  )
}
