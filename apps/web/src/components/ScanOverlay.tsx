// Draws what the scanner found on top of the camera picture. The colours always come with a sign.
import type { Ref } from 'react'
import type { FrameResult, Quad } from '../api/liveScan'
import { elementName, type Verdict } from './scan-verdict'

const COLOR = { OK: 'var(--color-st-released)', DIFFERENT: 'var(--color-st-blocked)', UNCLEAR: 'var(--color-st-waiting)' }
const path = (q: Quad) => `M${q.map((p) => p.join(' ')).join('L')}Z`

/** Only the corners of the label, so the frame does not hide anything. */
function corners(q: Quad): string {
  return q
    .map((p, i) => {
      const [a, b] = [q[(i + 3) % 4] ?? p, q[(i + 1) % 4] ?? p]
      const to = (o: [number, number]) => `${p[0] + (o[0] - p[0]) * 0.12} ${p[1] + (o[1] - p[1]) * 0.12}`
      return `M${to(a)}L${p.join(' ')}L${to(b)}`
    })
    .join('')
}

/** `marks`: the group that follows a moving label. */
export function ScanOverlay({ result, view, hover, marks }: { result: FrameResult | null; view: Verdict; hover: string | null; marks?: Ref<SVGGElement> }) {
  const [w, h] = result?.frame ?? [1280, 720]
  const u = w / 1280 // sizes below are for a 1280 wide picture
  if (!result || view.kind === 'search')
    return (
      <svg viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full" aria-hidden="true">
        <g className="scan-guide" fill="none" stroke="var(--color-accent)" strokeWidth={4 * u} strokeLinecap="round">
          <path d={corners([[w * 0.2, h * 0.13], [w * 0.8, h * 0.13], [w * 0.8, h * 0.87], [w * 0.2, h * 0.87]])} />
        </g>
      </svg>
    )
  const frame = view.kind === 'match' ? COLOR.OK : view.kind === 'stop' ? COLOR.DIFFERENT : 'var(--color-accent)'
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full" aria-hidden="true">
      <g ref={marks}>
      {result.outline.length === 4 && <path d={corners(result.outline)} fill="none" stroke={frame} strokeWidth={7 * u} strokeLinecap="round" strokeLinejoin="round" />}
      {result.elements.map((e, i) => {
        const state = view.states[e.key] ?? 'UNCLEAR'
        const wrong = state === 'DIFFERENT'
        const [x, y] = e.quad.reduce((a, p) => (p[0] > a[0] ? p : a))
        return (
          <g key={e.key} className="scan-box" style={{ animationDelay: `${i * 70}ms` }} opacity={hover && hover !== e.key ? 0.25 : 1}>
            <path
              d={path(e.quad)}
              fill={COLOR[state]}
              fillOpacity={wrong ? 0.28 : 0.08}
              stroke={COLOR[state]}
              strokeWidth={(wrong || hover === e.key ? 5 : 2.5) * u}
              strokeDasharray={state === 'UNCLEAR' ? `${9 * u} ${7 * u}` : undefined}
              strokeLinejoin="round"
            />
            {state !== 'UNCLEAR' && (
              <g transform={`translate(${x} ${y}) scale(${u})`}>
                <circle r="13" fill={COLOR[state]} />
                <path d={wrong ? 'M-5 -5 5 5M5 -5-5 5' : 'M-6 .5-1.500 5 6-4.500'} fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
              </g>
            )}
          </g>
        )
      })}
      {result.elements.map((e) => {
        if (view.states[e.key] !== 'DIFFERENT') return null
        const [x, y] = [Math.min(...e.quad.map((p) => p[0])), Math.min(...e.quad.map((p) => p[1]))]
        const text = elementName(e.key)
        return (
          <g key={e.key} transform={`translate(${x} ${Math.max(y - 8 * u, 34 * u)}) scale(${u})`}>
            <rect x="-2" y="-30" width={text.length * 10 + 22} height="30" rx="5" fill={COLOR.DIFFERENT} />
            <text x="8" y="-9" fontSize="20" fontWeight="650" fill="#fff">{text}</text>
          </g>
        )
      })}
      </g>
    </svg>
  )
}
