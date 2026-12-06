import type { BuildState } from '../views/registry'

export function StatusBadge({ state }: { state: BuildState }) {
  const cls =
    state === 'BUILT'
      ? 'bg-emerald-100 text-emerald-800 ring-emerald-300'
      : 'bg-slate-100 text-slate-600 ring-slate-300'
  return (
    <span className={`rounded px-1.5 py-0.5 text-[11px] font-semibold tracking-wide ring-1 ${cls}`}>
      {state}
    </span>
  )
}
