// The checked page with every required element marked where it belongs on this label.
import type { ElementStatus, UploadCheckResult } from '../api/compliance'
import { STATUS } from './check-status'

export function PageMarks({ result, hover }: { result: UploadCheckResult; hover: string | null }) {
  const status = new Map<string, ElementStatus>(result.elements.map((e) => [e.element_key, e.status]))
  return (
    <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-paper">
      <img src={`data:image/png;base64,${result.page_png_b64}`} alt="The checked page" className="block w-full" />
      {result.marks.map((m, i) => {
        const s = STATUS[status.get(m.element_key) ?? 'UNKNOWN']
        const [x0, y0, x1, y1] = m.box.map((v) => v * 100) as [number, number, number, number]
        const dim = hover !== null && hover !== m.element_key
        return (
          <span
            key={`${m.element_key}-${i}`}
            className="scan-box absolute rounded-xs"
            style={{
              left: `${x0}%`, top: `${y0}%`, width: `${x1 - x0}%`, height: `${y1 - y0}%`,
              border: `${s.bad || hover === m.element_key ? 3 : 1.5}px ${s.dashed ? 'dashed' : 'solid'} ${s.color}`,
              background: `color-mix(in oklab, ${s.color} ${s.bad ? 26 : 9}%, transparent)`,
              opacity: dim ? 0.2 : 1,
              animationDelay: `${i * 60}ms`,
            }}
          >
            <span className="absolute -top-2.5 -right-2.5 flex h-5 w-5 items-center justify-center rounded-full" style={{ background: s.color }}>
              <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={s.icon} /></svg>
            </span>
          </span>
        )
      })}
    </div>
  )
}
