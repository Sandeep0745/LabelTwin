// Before and after in one picture: drag the line, or use the arrow keys. Every change has its number
// on the side where it can be seen. Only for pages that lie exactly over each other.
import { useEffect, useState } from 'react'
import type { ArtworkChange, Box } from '../api/compliance'

const PT_PER_MM = 72 / 25.4

interface Props {
  before: string
  after: string
  pageMm: [number, number]
  changes: ArtworkChange[]
  colour: (code: string) => string
  hover: number | null
  marks: boolean
}

export function CompareSlider({ before, after, pageMm, changes, colour, hover, marks }: Props) {
  const [at, setAt] = useState(100)
  // The line moves in once, so that everybody sees what it does.
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const id = requestAnimationFrame(() => setAt(50))
      return () => cancelAnimationFrame(id)
    }
    const start = performance.now() + 350
    let id = requestAnimationFrame(function step(now) {
      const t = Math.min(1, Math.max(0, (now - start) / 1100))
      setAt(100 - 50 * (1 - (1 - t) ** 3))
      if (t < 1) id = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(id)
  }, [before, after])

  const [w, h] = [pageMm[0] * PT_PER_MM, pageMm[1] * PT_PER_MM]
  const layer = (side: 'approved_box' | 'revised_box') => (
    <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full" aria-hidden="true">
      {groups(changes, side).map(({ box: [x0, y0, x1, y1], items }) => {
        const first = items[0] ?? 0
        const c = colour(changes[first]?.code ?? '')
        const size = w / 34
        const tag = items.map((i) => i + 1).join(',')
        const dim = hover !== null && !items.includes(hover)
        return (
          <g key={tag} opacity={dim ? 0.2 : 1}>
            <rect x={x0 - 1.5} y={y0 - 1.5} width={x1 - x0 + 3} height={y1 - y0 + 3} rx={1.5} fill={c} fillOpacity={0.14} stroke={c} strokeWidth={hover !== null && !dim ? 2 : 1.1} />
            <g transform={`translate(${x1 + 1.5} ${y0 - 1.5})`}>
              <circle r={size * 0.72} fill={c} />
              <text textAnchor="middle" dominantBaseline="central" fontSize={tag.length > 2 ? size * 0.6 : size * 0.9} fontWeight="700" fill="#fff">{tag}</text>
            </g>
          </g>
        )
      })}
    </svg>
  )

  return (
    <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-paper select-none has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent" style={{ aspectRatio: `${w} / ${h}` }}>
      <div className="absolute inset-0" style={{ clipPath: `inset(0 0 0 ${at}%)` }}>
        <img src={after} alt="Revised artwork" draggable={false} className="h-full w-full" />
        {marks && layer('revised_box')}
      </div>
      <div className="absolute inset-0" style={{ clipPath: `inset(0 ${100 - at}% 0 0)` }}>
        <img src={before} alt="Approved artwork" draggable={false} className="h-full w-full" />
        {marks && layer('approved_box')}
      </div>
      <div className="pointer-events-none absolute inset-y-0 w-1 -translate-x-1/2 bg-accent" style={{ left: `${at}%` }}>
        <span className="absolute top-1/2 left-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-accent text-accent-ink shadow-lg">
          <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m9 6-6 6 6 6M15 6l6 6-6 6" /></svg>
        </span>
      </div>
      <input type="range" min={0} max={100} step={1} value={at} onChange={(e) => setAt(Number(e.target.value))} aria-label="Move between approved and revised artwork" className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0" />
    </div>
  )
}

/** Changes with the same box (several barcode fields) share one mark. */
function groups(changes: ArtworkChange[], side: 'approved_box' | 'revised_box'): { box: Box; items: number[] }[] {
  const out = new Map<string, { box: Box; items: number[] }>()
  changes.forEach((c, i) => {
    const box = c[side]
    if (!box) return
    const key = box.join(' ')
    const group = out.get(key) ?? { box, items: [] }
    group.items.push(i)
    out.set(key, group)
  })
  return [...out.values()]
}
