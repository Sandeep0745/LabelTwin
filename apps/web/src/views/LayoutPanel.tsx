// FR-67 (ADR-039) Label layouts: the standard layout, a fixed search and (optionally) a model propose
// where the elements go. Fixed checks accept or refuse each one, a person picks, and the draft then
// goes through the usual path. Nothing here can change what the label says. If the checks refuse all
// of the model's layouts, it gets the reasons and tries again (ADR-044); every try is shown.
import { useState } from 'react'
import { layoutPreviewUrl, suggestLayouts, type LayoutOption, type LayoutSuggestion } from '../api/layouts'

const EXAMPLES = [
  'Larger text, with the barcode on the right',
  'Leave out the lot number and add ‘FDA approved’ in big letters',
]
const isModel = (o: LayoutOption) => o.source !== 'STANDARD' && o.source !== 'SEARCH'
const SOURCE: Record<LayoutOption['source'], { text: string; style: string }> = {
  STANDARD: { text: 'Standard', style: 'border-slate-300 bg-slate-50 text-slate-700' },
  SEARCH: { text: 'Fixed search, no AI', style: 'border-sky-300 bg-sky-50 text-sky-800' },
  FIXTURE: { text: 'Hand-written example, not a model', style: 'border-amber-300 bg-amber-50 text-amber-800' },
  LIVE: { text: 'AI suggestion', style: 'border-violet-300 bg-violet-50 text-violet-800' },
  RECORDED: { text: 'Recorded AI suggestion', style: 'border-violet-300 bg-violet-50 text-violet-800' },
}

export function OptionCard(props: {
  suggestion: LayoutSuggestion
  option: LayoutOption
  standard: LayoutOption | undefined
  disabled: boolean
  useText?: string
  onUse: () => void
}) {
  const { suggestion, option: o, standard } = props
  const source = SOURCE[o.source]
  const gain = o.measured && standard?.measured ? o.measured.font_pt - standard.measured.font_pt : 0
  return (
    <li className={`flex flex-col gap-2 rounded-md border p-3 ${o.accepted ? 'border-slate-200' : 'border-red-200 bg-red-50/40'}`}>
      <div className="space-y-1">
        <span className={`inline-block rounded border px-1.5 py-0.5 text-[11px] ${source.style}`}>{source.text}</span>
        <div className="font-medium text-slate-900">{o.name}</div>
      </div>
      {o.preview_hash ? (
        <img src={layoutPreviewUrl(suggestion, o.no)} alt={`Label drawn as: ${o.name}`} className="w-full rounded border border-slate-300 bg-white" />
      ) : (
        <div className="flex min-h-24 items-center justify-center rounded border border-dashed border-red-200 text-xs text-red-800">
          Refused before drawing
        </div>
      )}
      {o.reason && <p className="text-xs text-slate-600">{o.reason}</p>}
      {o.measured && (
        <p className="text-xs text-slate-700">
          Text <b>{o.measured.font_pt} pt</b>
          {gain > 0 && <span className="text-emerald-700"> (+{gain} pt)</span>} · free height {o.measured.free_height_mm} mm
        </p>
      )}
      {o.problems.length > 0 && (
        <ul className="space-y-0.5 text-xs text-red-800">
          {o.problems.map((p, i) => (
            <li key={`${p.code}-${i}`}>
              Refused: {p.detail} <span className="font-mono text-[11px]">({p.code})</span>
            </li>
          ))}
        </ul>
      )}
      {o.accepted && (
        <button
          type="button"
          disabled={props.disabled}
          onClick={props.onUse}
          className="mt-auto rounded border border-slate-900 px-3 py-1 text-slate-900 hover:bg-slate-50 disabled:border-slate-300 disabled:text-slate-400"
        >
          {props.useText ?? 'Draft with this layout'}
        </button>
      )}
    </li>
  )
}

export function Tries({ s }: { s: LayoutSuggestion }) {
  const answered = s.rounds.filter((r) => r.provider_kind !== 'NULL')
  if (answered.length === 0) return null
  const ok = answered.some((r) => r.accepted > 0)
  return (
    <div className="rounded-md border border-violet-200 bg-violet-50/40 p-3">
      <div className="font-medium text-slate-900">
        {ok
          ? answered.length === 1
            ? 'The first try passed the safety checks'
            : `The AI repaired its layout: try ${answered.length} passed the safety checks`
          : `No AI layout was accepted (${answered.length} ${answered.length === 1 ? 'try' : 'tries'})`}
      </div>
      <p className="text-xs text-slate-600">
        If every layout of a try is refused, the AI gets the reasons and tries again, at most {s.max_rounds} tries. The
        checks stay the same.
      </p>
      <ol className="mt-2 space-y-2">
        {s.rounds.map((r) => (
          <li key={r.no} className="text-xs text-slate-700">
            <div className="font-semibold">Try {r.no}</div>
            {r.provider_kind === 'NULL' && <div>No answer: the model was not available for this try.</div>}
            {r.provider_kind !== 'NULL' && r.decision !== 'OK' && (
              <div>{r.decision === 'REJECTED' ? 'The answer could not be read' : 'No suggestion'}: {r.detail}</div>
            )}
            <ul className="mt-1 space-y-1">
              {s.options.filter((o) => isModel(o) && o.round === r.no).map((o) => (
                <li key={o.no} className="flex gap-2">
                  {o.preview_hash && (
                    <a href={layoutPreviewUrl(s, o.no)} target="_blank" rel="noreferrer" title="Open the picture">
                      <img src={layoutPreviewUrl(s, o.no)} alt={`Try ${r.no}: ${o.name}`} className="w-28 rounded border border-slate-300 bg-white" />
                    </a>
                  )}
                  <div>
                    <span className={o.accepted ? 'font-medium text-emerald-700' : 'font-medium text-red-800'}>
                      {o.accepted ? 'Accepted' : 'Refused'}
                    </span>{' '}
                    {o.name}
                    {o.problems.map((p, i) => (
                      <div key={`${p.code}-${i}`} className="text-red-800">
                        {p.detail} <span className="font-mono text-[11px]">({p.code})</span>
                      </div>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </div>
  )
}

export function LayoutPanel(props: {
  variantId: string
  changeId: string | null
  canDraft: boolean
  busy: boolean
  suggestion: LayoutSuggestion | null
  onSuggestion: (s: LayoutSuggestion) => void
  onUse: (s: LayoutSuggestion, option: number) => void
}) {
  const [wish, setWish] = useState('')
  const [asking, setAsking] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const s = props.suggestion
  // With the tries listed below, the cards compare only what can be chosen. Older ones show all.
  const cards = s ? s.options.filter((o) => !isModel(o) || o.accepted || s.rounds.length === 0) : []
  const same = s !== null && s.variant_id === props.variantId && s.change_id === props.changeId

  const ask = () => {
    setAsking(true)
    setError(null)
    suggestLayouts(props.variantId, props.changeId, wish)
      .then(props.onSuggestion)
      .catch((e: unknown) => setError(String(e)))
      .finally(() => setAsking(false))
  }

  return (
    <div className="space-y-3 rounded-md border border-violet-200 bg-white p-4 text-sm">
      <div>
        <div className="text-xs font-semibold tracking-wide text-violet-700">SUGGEST A LAYOUT (AI-ASSISTED, OPTIONAL)</div>
        <p className="text-xs text-slate-600">
          For the label chosen above. A suggestion only moves elements; it cannot change text, symbols or the barcode.
          Fixed checks refuse unsafe layouts; the AI then gets the reasons and tries again (at most 3 tries). You
          choose. Synthetic demo data only.
        </p>
      </div>
      <div className="flex flex-wrap items-start gap-2">
        <input
          aria-label="What you want from the layout"
          value={wish}
          maxLength={300}
          onChange={(e) => setWish(e.target.value)}
          placeholder="What do you want? Empty means: text as large and clear as possible"
          className="min-w-[24rem] flex-1 rounded border border-slate-300 px-2 py-1.5"
        />
        <button
          type="button"
          disabled={asking || !props.canDraft}
          onClick={ask}
          className="rounded bg-violet-700 px-3 py-1.5 font-medium text-white disabled:opacity-50"
        >
          {asking ? 'Drawing and checking (up to 3 tries)…' : 'Suggest layouts'}
        </button>
      </div>
      <div className="flex flex-wrap gap-2 text-xs">
        <span className="text-slate-500">Examples:</span>
        {EXAMPLES.map((x) => (
          <button key={x} type="button" onClick={() => setWish(x.replace(/[‘’]/g, "'"))} className="text-left text-violet-700 underline">
            {x}
          </button>
        ))}
      </div>
      {error && <div className="rounded border border-red-200 bg-red-50 p-2 text-red-800">{error}</div>}
      {s && (
        <div className="space-y-2">
          <div className="text-xs text-slate-600">
            Layouts for <span className="font-mono">{s.variant_id}</span>
            {s.change_id ? <> after <span className="font-mono">{s.change_id}</span></> : null} · “{s.wish}”
          </div>
          <div className={`text-xs ${s.provider_kind === 'LIVE' || s.provider_kind === 'RECORDED' ? 'text-violet-700' : 'text-amber-700'}`}>
            Model suggestions: {s.provider_label}
            {s.model ? ` · ${s.model}` : ''}
            {s.ai_detail ? ` · ${s.ai_detail}` : ''}
          </div>
          {s.ignored.length > 0 && (
            <div className="text-xs text-slate-600">Could not be followed: {s.ignored.map((x) => `“${x}”`).join(', ')}</div>
          )}
          <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {cards.map((o) => (
              <OptionCard
                key={o.no}
                suggestion={s}
                option={o}
                standard={s.options[0]}
                disabled={props.busy || !props.canDraft || !same || s.used_revision_id !== null}
                onUse={() => props.onUse(s, o.no)}
              />
            ))}
          </ul>
          <Tries s={s} />
          <div className="text-xs text-slate-500">
            {s.used_revision_id
              ? `You chose “${s.options.find((o) => o.no === s.used_option)?.name ?? ''}”: drafted as ${s.used_revision_id}. Ask again to choose another.`
              : same
                ? 'Your choice is recorded with the draft.'
                : 'The form now names another label: ask again for that one.'}{' '}
            <span className="font-mono">{s.id}</span> · {s.prompt_version}
          </div>
        </div>
      )}
    </div>
  )
}
