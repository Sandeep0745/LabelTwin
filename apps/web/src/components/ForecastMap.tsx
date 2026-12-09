// The forecast heatmap: one row per possible change, one column per label in effect. The number in a
// cell is how many parts of that label would fail, so colour is never the only sign.
import { useState } from 'react'
import type { Cells, ForecastCell, ForecastReport, ForecastRow } from '../api/forecast'
import type { Variant } from '../api/labels'
import { LANGUAGE, labelName, packName } from './label-state'
import { shortTitle, summary } from './forecast-text'

const GROUPS: { kind: ForecastRow['kind']; title: string }[] = [
  { kind: 'NEW_RULE', title: 'A new rule is added' },
  { kind: 'RULE_TEXT', title: 'A rule of today asks for something else' },
  { kind: 'PRODUCT', title: 'The product changes' },
]
function groupBy(items: Variant[], key: (v: Variant) => string): [string, Variant[]][] {
  const out = new Map<string, Variant[]>()
  for (const v of items) out.set(key(v), [...(out.get(key(v)) ?? []), v])
  return [...out]
}
const parts = (c: ForecastCell) => c.missing.length + c.outdated.length
const fill = (n: number) => `color-mix(in oklab, var(--color-st-blocked) ${Math.min(100, 58 + n * 14)}%, var(--color-slate-50))`

function Cell({ cell, tall, lit, delay, onPoint, onPick }: {
  cell: ForecastCell | undefined
  tall: boolean
  lit: boolean
  delay: number
  onPoint: (on: boolean) => void
  onPick?: () => void
}) {
  const fails = cell?.state === 'FAILS'
  return (
    <span
      onMouseEnter={() => onPoint(true)}
      onMouseLeave={() => onPoint(false)}
      onClick={onPick}
      className={`cell-in flex items-center justify-center rounded-[3px] font-mono text-[11px] font-semibold transition-[height,filter] duration-300 ${
        tall ? 'h-9' : 'h-5'
      } ${onPick ? 'cursor-pointer' : ''} ${lit ? 'brightness-125 outline-1 outline-slate-900' : ''}`}
      style={{
        animationDelay: `${delay}ms`,
        color: fails && parts(cell) < 3 ? 'var(--color-slate-900)' : 'var(--color-rail)',
        background: fails ? fill(parts(cell)) : cell ? 'var(--color-st-waiting)' : 'var(--color-slate-100)',
      }}
    >
      {fails ? parts(cell) : cell ? '?' : ''}
    </span>
  )
}

export function ForecastMap({ report, row, label, onPick }: {
  report: ForecastReport
  row: string | null
  label: string | null
  onPick: (row: string, label: string | null) => void
}) {
  const [pointed, setPointed] = useState<{ row: string; label: string } | null>(null)
  // Columns: market and language, then pack, then product. A narrow gap separates the groups.
  const rank = (v: Variant) => [v.market === 'US' ? 0 : 1, ['en', 'de', 'fr'].indexOf(v.language), v.pack_level === 'unit' ? 0 : 1]
  const labels = [...report.labels].sort((a, b) => {
    const [x, y] = [rank(a), rank(b)]
    return (x[0] ?? 0) - (y[0] ?? 0) || (x[1] ?? 0) - (y[1] ?? 0) || (x[2] ?? 0) - (y[2] ?? 0) || a.sku.localeCompare(b.sku)
  })
  const blocks = groupBy(labels, (v) => `${v.market} ${LANGUAGE[v.language] ?? v.language}`)
  const columns = `minmax(11rem, 22rem) ${blocks.map(([, b]) => `repeat(${b.length}, minmax(1.05rem, 1fr))`).join(' 0.35rem ')} 3rem`
  const shownLabel = labels.find((v) => v.variant_id === pointed?.label)
  const shownCells: Cells | undefined = pointed?.row === 'today' ? report.today : report.rows.find((r) => r.id === pointed?.row)?.cells

  const line = (id: string, title: string, cells: Cells, fails: number, y: number, onRow?: () => void) => {
    const chosen = row === id
    return (
      <div key={id} className={`grid items-center gap-[3px] rounded-md py-[2px] ${chosen ? 'bg-slate-50 outline-1 -outline-offset-1 outline-accent' : ''}`} style={{ gridTemplateColumns: columns }}>
        {onRow ? (
          <button
            type="button"
            aria-pressed={chosen}
            title={title}
            onClick={onRow}
            className={`truncate px-2 text-left text-[13px] ${chosen ? 'font-semibold text-accent' : 'text-slate-700 hover:text-slate-900'}`}
          >
            {title}
          </button>
        ) : (
          <span className="truncate px-2 text-[13px] text-slate-600">{title}</span>
        )}
        {blocks.flatMap(([name, block], b) => [
          ...(b > 0 ? [<span key={`${name} gap`} />] : []),
          ...block.map((v, i) => (
            <Cell
              key={v.variant_id}
              cell={cells[v.variant_id]}
              tall={chosen}
              lit={(pointed?.row === id && pointed.label === v.variant_id) || (chosen && label === v.variant_id)}
              delay={y * 28 + (b * 8 + i) * 7}
              onPoint={(on) => setPointed(on ? { row: id, label: v.variant_id } : null)}
              onPick={onRow && (() => onPick(id, v.variant_id))}
            />
          )),
        ])}
        <span className={`pr-2 text-right text-[13px] tabular-nums ${fails ? 'font-semibold text-slate-900' : 'text-slate-500'}`}>{fails}</span>
      </div>
    )
  }

  return (
    <div>
      <div className="overflow-x-auto pb-1">
        <div className="min-w-[52rem]">
          <div className="grid items-end gap-[3px] pb-1 text-xs text-slate-600" style={{ gridTemplateColumns: columns }}>
            <span className="px-2">If this happens</span>
            {blocks.flatMap(([name, block], b) => [
              ...(b > 0 ? [<span key={`${name} gap`} />] : []),
              <span key={name} className="truncate font-semibold text-slate-700" style={{ gridColumn: `span ${block.length}` }}>{name}</span>,
            ])}
            <span className="pr-2 text-right">Fail</span>
          </div>
          <div className="grid gap-[3px] pb-1 text-[11px] text-slate-500" aria-hidden="true" style={{ gridTemplateColumns: columns }}>
            <span />
            {blocks.flatMap(([name, block], b) => [
              ...(b > 0 ? [<span key={`${name} gap`} />] : []),
              ...groupBy(block, (v) => v.pack_level).map(([pack, vs]) => (
                <span key={`${name} ${pack}`} className="truncate" style={{ gridColumn: `span ${vs.length}` }}>{packName(pack)}</span>
              )),
            ])}
          </div>
          {line('today', 'Today, without any change', report.today, Object.values(report.today).filter((c) => c?.state === 'FAILS').length, 0)}
          {GROUPS.map((g) => {
            const all = report.rows.filter((r) => r.kind === g.kind)
            const hit = all.filter((r) => r.fails + r.review > 0)
            const none = all.filter((r) => r.fails + r.review === 0)
            if (all.length === 0) return null
            return (
              <div key={g.kind} className="pt-3">
                <h3 className="px-2 pb-1 text-xs text-slate-500">{g.title}</h3>
                {hit.map((r) => line(r.id, shortTitle(r.title), r.cells, r.fails, report.rows.indexOf(r) + 1, () => onPick(r.id, null)))}
                {none.length > 0 && (
                  <p className="px-2 pt-1 text-xs text-slate-500">No label touched: {none.map((r) => shortTitle(r.title)).join('; ')}.</p>
                )}
              </div>
            )
          })}
        </div>
      </div>
      <div className="mt-3 flex min-h-10 flex-wrap items-center gap-x-5 gap-y-1.5 border-t border-slate-200 pt-3 text-xs text-slate-600">
        <span className="inline-flex items-center gap-2">
          <span className="flex h-4 w-4 items-center justify-center rounded-[3px] font-mono text-[11px] font-semibold text-slate-900" style={{ background: fill(1) }}>1</span>
          Would fail: number of parts
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="flex h-4 w-4 items-center justify-center rounded-[3px] bg-st-waiting font-mono text-[11px] font-semibold text-rail">?</span>
          A person must look
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-4 w-4 rounded-[3px] bg-slate-100" />
          Nothing new
        </span>
        {shownLabel && (
          <span className="w-full text-slate-700 xl:ml-auto xl:w-auto">
            <span className="font-mono text-slate-900">{shownLabel.sku}</span> · {labelName(shownLabel)}: {summary(shownCells?.[shownLabel.variant_id])}
          </span>
        )}
      </div>
    </div>
  )
}
