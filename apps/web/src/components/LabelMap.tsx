// Every label variant as one cell: products down, pack level × market × language across. The frame is
// the finder pattern of a DataMatrix, the barcode printed on each of these labels.
import { useState } from 'react'
import { STATE, STATE_ORDER, labelName, packName, type LabelState, type MapLabel } from './label-state'

const DASH = 'repeating-linear-gradient(DIR, var(--color-accent) 0 8px, transparent 8px 16px)'

function Mark({ state, className = 'h-4 w-4' }: { state: LabelState; className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden="true">
      {state === 'waiting' && <circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" strokeWidth="1.5" />}
      <path d={STATE[state].icon} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function StateTag({ state }: { state: LabelState }) {
  return (
    <span className="inline-flex items-center gap-2 text-xs text-slate-700">
      <span className="flex h-4 w-4 items-center justify-center rounded-sm text-rail" style={{ background: STATE[state].color }}>
        <Mark state={state} className="h-3.5 w-3.5" />
      </span>
      {STATE[state].text}
    </span>
  )
}

export function LabelMap({ labels, selected, onSelect, highlight, scores, busy }: {
  labels: MapLabel[]
  selected: string | null
  onSelect: (variantId: string) => void
  highlight: ReadonlySet<string> | null // only these stay bright (a regulation alert's labels)
  scores: ReadonlyMap<string, number> | null // release-risk points: the map shows these instead of the state
  busy: boolean
}) {
  const [pointed, setPointed] = useState<string | null>(null)
  const skus = [...new Set(labels.map((l) => l.sku))]
  const key = (l: MapLabel) => `${l.pack_level}|${l.market}|${l.language}`
  const columns = [...new Map(labels.map((l) => [key(l), l])).values()].sort(
    (a, b) =>
      b.pack_level.localeCompare(a.pack_level) || b.market.localeCompare(a.market) ||
      ['en', 'de', 'fr'].indexOf(a.language) - ['en', 'de', 'fr'].indexOf(b.language),
  )
  const packs = [...new Set(columns.map((c) => c.pack_level))]
  const byCell = new Map(labels.map((l) => [`${l.sku}|${key(l)}`, l]))
  const top = Math.max(1, ...(scores?.values() ?? []))
  const shown = labels.find((l) => l.variant_id === (pointed ?? selected))
  const present = STATE_ORDER.filter((s) => labels.some((l) => l.state === s))
  const grid = { gridTemplateColumns: `minmax(6.5rem, auto) repeat(${columns.length}, minmax(2rem, 1fr))` }

  return (
    <div>
      <div className="overflow-x-auto">
        <div className="relative min-w-[32rem] overflow-hidden p-5">
          {/* finder pattern: solid left and bottom, dashed top and right */}
          <span aria-hidden="true" className="absolute inset-y-0 left-0 w-2 bg-accent" />
          <span aria-hidden="true" className="absolute inset-x-0 bottom-0 h-2 bg-accent" />
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-2" style={{ background: DASH.replace('DIR', '90deg') }} />
          <span aria-hidden="true" className="absolute inset-y-0 right-0 w-2" style={{ background: DASH.replace('DIR', '0deg') }} />
          {busy && (
            <span aria-hidden="true" className="sweep pointer-events-none absolute inset-y-0 left-0 z-10 w-1/5 bg-gradient-to-r from-transparent via-accent/35 to-transparent" />
          )}

          <div className="grid gap-1" style={grid}>
            <span />
            {packs.map((p) => (
              <span key={p} className="pb-0.5 text-xs font-semibold text-slate-700" style={{ gridColumn: `span ${columns.filter((c) => c.pack_level === p).length}` }}>
                {packName(p)}
              </span>
            ))}
            <span />
            {columns.map((c) => (
              <span key={key(c)} className="pb-1 text-center font-mono text-[11px] leading-tight text-slate-500">
                {c.market}<br />{c.language}
              </span>
            ))}
            {skus.map((sku, row) => [
              <span key={sku} className="self-center pr-2 font-mono text-xs whitespace-nowrap text-slate-700">{sku}</span>,
              ...columns.map((c, col) => {
                const l = byCell.get(`${sku}|${key(c)}`)
                if (!l) return <span key={key(c)} />
                const score = scores?.get(l.variant_id) ?? 0
                const share = Math.round(12 + (score / top) * 78)
                const dim = highlight !== null && !highlight.has(l.variant_id)
                const baseline = !scores && l.state === 'baseline'
                return (
                  <button
                    key={key(c)}
                    type="button"
                    aria-pressed={selected === l.variant_id}
                    aria-label={`${sku}, ${labelName(l)}: ${scores ? `${score} risk points` : STATE[l.state].text}`}
                    onClick={() => onSelect(l.variant_id)}
                    onMouseEnter={() => setPointed(l.variant_id)}
                    onMouseLeave={() => setPointed(null)}
                    onFocus={() => setPointed(l.variant_id)}
                    onBlur={() => setPointed(null)}
                    className={`${!scores && l.state === 'affected' ? 'cell-hit' : 'cell-in'} flex h-10 items-center justify-center rounded-sm font-mono text-xs font-semibold transition-[opacity,filter,background-color] duration-500 hover:brightness-125 ${
                      dim ? 'opacity-20' : ''
                    } ${selected === l.variant_id ? 'outline-2 outline-offset-1 outline-slate-900' : ''} ${baseline ? 'text-slate-500' : ''}`}
                    style={{
                      animationDelay: `${(row + col) * (l.state === 'affected' ? 45 : 25)}ms`,
                      background: scores
                        ? `color-mix(in oklab, var(--color-accent) ${share}%, var(--color-slate-50))`
                        : baseline ? 'var(--color-slate-100)' : STATE[l.state].color,
                      color: scores ? (share > 45 ? 'var(--color-rail)' : 'var(--color-slate-900)') : baseline ? undefined : 'var(--color-rail)',
                    }}
                  >
                    {scores ? score : <Mark state={l.state} />}
                  </button>
                )
              }),
            ])}
          </div>
        </div>
      </div>

      <div className="mt-3 flex min-h-5 flex-wrap items-center gap-x-5 gap-y-1.5">
        {scores ? (
          <span className="text-xs text-slate-600">Risk points per label: more points, brighter cell. A fixed points list, not a probability.</span>
        ) : (
          present.map((s) => <StateTag key={s} state={s} />)
        )}
        {shown && (
          <span className="ml-auto text-xs text-slate-600">
            <span className="font-mono text-slate-900">{shown.sku}</span> · {labelName(shown)}
          </span>
        )}
      </div>
    </div>
  )
}
