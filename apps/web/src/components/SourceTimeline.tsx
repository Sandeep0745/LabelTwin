// When each law text was saved and what the automatic check found, one line per text. The axis is
// the day a text was saved here, not the day the law changed.
import type { SourceEntry, WatchState } from '../api/sources'
import { day, moment, pointsOf, sourceName, type Mark, type Point } from './source-text'

const ICON: Record<Mark, string> = {
  used: 'M5.2 4h5.6v8.4L8 10.3l-2.8 2.1z',
  same: 'm4 8.5 2.8 2.8L12 5.5',
  changed: 'M8 3.8v5M8 11.2v1',
  reviewed: 'm4 8.5 2.8 2.8L12 5.5',
  unknown: 'M6.5 8h3',
}
const COLOR: Record<Mark, string> = {
  used: 'var(--color-accent)',
  same: 'var(--color-st-released)',
  changed: 'var(--color-st-waiting)',
  reviewed: 'var(--color-slate-500)',
  unknown: 'var(--color-slate-400)',
}
const LEGEND: [Mark, string][] = [
  ['used', 'Text our rules use'],
  ['same', 'Newer text, nothing changed for us'],
  ['changed', 'A clause changed: review it'],
  ['reviewed', 'Changed and reviewed'],
]
const DAY = 86_400_000

function Dot({ mark, simulated }: { mark: Mark; simulated: boolean }) {
  return (
    <span
      className={`flex h-7 w-7 items-center justify-center rounded-full text-rail ${simulated ? 'outline-2 outline-offset-2 outline-fuchsia-500 outline-dashed' : ''}`}
      style={{ background: COLOR[mark] }}
    >
      <svg viewBox="0 0 16 16" className="h-5 w-5" aria-hidden="true">
        <path d={ICON[mark]} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  )
}

export function SourceTimeline({ sources, watch, chosen, onChoose }: {
  sources: SourceEntry[]
  watch: WatchState
  chosen: { source: string; version: string | null } | null
  onChoose: (p: Point) => void
}) {
  const rows = sources.map((s) => ({ s, points: pointsOf(s, watch) }))
  const all = rows.flatMap((r) => r.points)
  const check = watch.last_check ? Date.parse(watch.last_check.at) : null
  const from = Math.min(...all.map((p) => Date.parse(p.at))) - DAY
  const to = Math.max(...all.map((p) => Date.parse(p.at)), check ?? 0, watch.next_check ? Date.parse(watch.next_check) : 0) + DAY / 2
  const x = (t: number) => `${((t - from) / (to - from)) * 100}%`
  const step = Math.max(1, Math.ceil((to - from) / DAY / 6))
  const ticks = Array.from({ length: 7 }, (_, i) => from + DAY * (0.5 + i * step)).filter((t) => t < to - DAY)
  const marks = new Set(all.map((p) => p.mark))
  const picked = all.find((p) => p.source === chosen?.source && p.version === chosen.version)

  return (
    <div>
      <div className="overflow-x-auto">
        <div className="min-w-[46rem]">
          <div className="grid grid-cols-[15rem_1fr] items-center">
            <span className="text-[11px] text-slate-500">Day the text was saved here</span>
            <div className="relative h-5 text-[11px] text-slate-500">
              {ticks.map((t) => <span key={t} className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: x(t) }}>{day(new Date(t).toISOString()).replace(/ \d{4}$/, '')}</span>)}
            </div>
          </div>
          <div className="relative">
            {check !== null && (
              <div className="pointer-events-none absolute inset-y-0 right-0 left-60">
                <span aria-hidden="true" className="absolute inset-y-0 w-px bg-accent/60" style={{ left: x(check) }} />
              </div>
            )}
            {rows.map(({ s, points }, row) => (
              <div key={s.source} className="grid grid-cols-[15rem_1fr] items-center">
                <span className="pr-4 text-sm leading-tight text-slate-800">{sourceName(s.source, s.title)}</span>
                <div className="relative h-14">
                  <span aria-hidden="true" className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded bg-slate-200" style={{ left: x(Date.parse(points[0]?.at ?? '')), right: check === null ? 0 : `calc(100% - ${x(check)})` }} />
                  {points.map((p, i) => {
                    const on = chosen?.source === p.source && chosen.version === p.version
                    return (
                      <button
                        key={p.version ?? 'used'}
                        type="button"
                        title={p.text}
                        aria-label={`${sourceName(p.source, s.title)}: ${p.text}`}
                        aria-pressed={on}
                        onClick={() => onChoose(p)}
                        className={`cell-in absolute top-1/2 -mt-3.5 -ml-3.5 rounded-full hover:brightness-125 ${on ? 'ring-2 ring-slate-900 ring-offset-4 ring-offset-white' : ''}`}
                        style={{ left: x(Date.parse(p.at)), animationDelay: `${(row * 2 + i) * 90}ms` }}
                      >
                        <Dot mark={p.mark} simulated={p.simulated} />
                      </button>
                    )
                  })}
                </div>
              </div>
            ))}
          </div>
          {check !== null && (
            <div className="relative ml-60 h-5 text-[11px] text-accent">
              <span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: x(check) }}>Checked {moment(new Date(check).toISOString())}</span>
            </div>
          )}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-slate-200 pt-3 text-xs text-slate-600">
        {LEGEND.filter(([m]) => marks.has(m)).map(([m, text]) => (
          <span key={m} className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-full" style={{ background: COLOR[m] }} />{text}</span>
        ))}
        {all.some((p) => p.simulated) && (
          <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-full outline-1 outline-offset-1 outline-fuchsia-500 outline-dashed" />Simulated demo text, not law</span>
        )}
      </div>
      {picked && <p className="mt-2 text-sm text-slate-800">{sourceName(picked.source)}. {picked.text}.</p>}
    </div>
  )
}
