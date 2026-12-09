// FR-76 (ADR-045) Agent Run: one request goes through impact, writer, designer, checker and audit.
// Every step shows what it got, what it made and who did it. The run stops for a person each time:
// wording approval, the change, the layout, and at the end the RA and QA signatures.
// The steps of one answer appear one after the other; while labels are checked, the map follows the
// states the server saves, label by label.
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { LAST_RUN, continueRun, fetchRun, fetchRuns, startRun, type AgentName, type AgentRun, type AgentRunRow, type AgentStage, type AgentStep } from '../api/agentRuns'
import type { FactRow } from '../api/changePrompts'
import { fetchImpact, type ImpactResponse } from '../api/changes'
import { artworkUrl, fetchVariants, hashParam, type Variant } from '../api/labels'
import { AgentPipeline } from '../components/AgentPipeline'
import { LabelMap } from '../components/LabelMap'
import { LabelPreview } from '../components/LabelPreview'
import { MicButton } from '../components/MicButton'
import { labelName, stateOf, type MapLabel } from '../components/label-state'
import { useSession } from '../components/session-context'
import { OptionCard, Tries } from './LayoutPanel'

const STAGE: Record<AgentStage, string> = {
  WAITING_WORDING: 'waiting for wording approval',
  WAITING_CONFIRM: 'waiting for confirmation',
  WAITING_LAYOUT: 'waiting for a layout choice',
  WAITING_SIGNATURES: 'with RA and QA',
  STOPPED: 'stopped',
}
const EXAMPLES = [
  'The 20 cm triple lumen catheter now has a shelf life of 30 months',
  'All catheters are now MR Conditional',
  'All catheters are now sterilised by radiation instead of ethylene oxide',
  'Shelf life of the catheters goes up by 6 months',
]
const STEP_MS = 800 // pause between two steps of the same answer
const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
const BUTTON = 'rounded-md bg-slate-900 px-5 py-2.5 font-semibold text-white disabled:opacity-50'
const UNCHECKED = new Set(['DRAFT', 'AUTHORING', 'VALIDATING'])

function Elapsed() {
  const [s, setS] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setS((x) => x + 1), 1000)
    return () => clearInterval(t)
  }, [])
  return <span className="tabular-nums">{s} s</span>
}

// ---- the request ----

function Composer({ busy, engineer, onStart, onCancel }: { busy: boolean; engineer: boolean; onStart: (text: string, wish: string) => void; onCancel?: () => void }) {
  const [text, setText] = useState('')
  const [wish, setWish] = useState('')
  return (
    <form
      className={`${PANEL} space-y-3`}
      onSubmit={(e) => {
        e.preventDefault()
        onStart(text, wish)
      }}
    >
      <textarea
        aria-label="Your request"
        value={text}
        maxLength={500}
        rows={2}
        onChange={(e) => setText(e.target.value)}
        placeholder="What changed about the product?"
        className="w-full rounded-md border border-slate-300 px-3 py-2 text-lg text-slate-900"
      />
      <div className="flex flex-wrap gap-2">
        <input
          aria-label="Wish for the layout"
          value={wish}
          maxLength={300}
          onChange={(e) => setWish(e.target.value)}
          placeholder="Wish for the layout (optional), e.g. Larger text, with the barcode on the right"
          className="min-w-[14rem] flex-1 rounded-md border border-slate-300 px-3 py-2"
        />
        <MicButton disabled={busy || !engineer} onText={(said) => setText((t) => `${t} ${said}`.trim().slice(0, 500))} />
        {onCancel && <button type="button" onClick={onCancel} className="rounded-md border border-slate-300 px-4 py-2">Cancel</button>}
        <button type="submit" disabled={busy || !engineer || !text.trim()} className={BUTTON}>Start run</button>
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1">
        {EXAMPLES.map((x) => (
          <button key={x} type="button" onClick={() => setText(x)} className="text-left text-slate-600 underline decoration-slate-300 underline-offset-4 hover:text-accent">{x}</button>
        ))}
      </div>
      {!engineer && <p className="text-amber-800">Sign in as an engineer to start or continue a run. Every signed-in user can follow one.</p>}
    </form>
  )
}

// ---- before and after ----

const UNITS = ['months', 'cm', 'mm', 'fr']
const ACRONYMS = ['mri', 'mr', 'udi', 'ce']
function factName(key: string): { name: string; unit: string } {
  const words = key.split('_')
  const unit = UNITS.includes(words.at(-1) ?? '') ? (words.pop() ?? '') : ''
  const name = words.map((w) => (ACRONYMS.includes(w) ? w.toUpperCase() : w)).join(' ')
  return { name: name.charAt(0).toUpperCase() + name.slice(1), unit }
}
const value = (v: unknown) => (v === true ? 'yes' : v === false ? 'no' : v === null ? 'not set' : String(v))

function BeforeAfter({ row }: { row: FactRow }) {
  const { name, unit } = factName(row.fact)
  const before = [...new Set(Object.values(row.before).map(value))].join(', ')
  return (
    <div>
      <div className="text-sm text-slate-600">{name}{unit && `, ${unit}`}</div>
      <div className="mt-1 flex flex-wrap items-baseline gap-x-4 [font-stretch:112%]">
        <span className="text-2xl text-slate-500 line-through decoration-2">{before}</span>
        <span className="text-4xl font-bold text-accent">{value(row.after)}</span>
      </div>
      <div className="mt-1 font-mono text-xs text-slate-500">{Object.keys(row.before).join(' · ')}</div>
    </div>
  )
}

/** Distinct printed differences over all affected labels, most frequent first. */
function printedChanges(impact: ImpactResponse) {
  const found = new Map<string, { what: string; before: string | null; after: string | null; labels: number }>()
  for (const v of impact.affected)
    for (const fields of Object.values(v.printed_changes ?? {}))
      for (const [what, [before, after]] of Object.entries(fields)) {
        if ((before ?? '') === (after ?? '')) continue // a symbol without text: nothing to read
        const key = JSON.stringify([what, before, after])
        const seen = found.get(key)
        if (seen) seen.labels += 1
        else found.set(key, { what, before, after, labels: 1 })
      }
  return [...found.values()].sort((a, b) => b.labels - a.labels)
}

function OnTheLabels({ impact }: { impact: ImpactResponse }) {
  const changes = printedChanges(impact)
  const usual = impact.where_used_baseline
  const missed = usual.variants_missed.length
  const invisible = new Set(Object.values(usual.new_elements_not_findable).flat()).size
  return (
    <>
      {changes.length > 0 && (
        <div>
          <div className="text-sm text-slate-600">What changes in print</div>
          <ul className="mt-1 divide-y divide-slate-100 text-sm">
            {changes.slice(0, 4).map((c) => (
              <li key={`${c.what}${c.before}${c.after}`} className="flex flex-wrap items-baseline gap-x-2 py-1.5">
                <span className="text-slate-700">{c.what}</span>
                <span className="text-slate-500 line-through">{c.before || 'nothing'}</span>
                <span className="font-semibold text-slate-900">{c.after || 'removed'}</span>
                <span className="ml-auto text-xs text-slate-500">{c.labels} {c.labels === 1 ? 'label' : 'labels'}</span>
              </li>
            ))}
          </ul>
          {changes.length > 4 && <p className="text-xs text-slate-500">and {changes.length - 4} more in the Impact Workspace</p>}
        </div>
      )}
      {(missed > 0 || invisible > 0) && (
        <p className="rounded-md bg-slate-50 px-3 py-2 text-sm text-slate-700">
          Searching the old labels (the usual way) would{' '}
          <b className="text-slate-900">
            {missed > 0 ? `miss ${missed} of these ${impact.affected.length} labels` : `not name ${invisible} new ${invisible === 1 ? 'element' : 'elements'}`}
          </b>
          {missed === 0 && ', because no label carries them yet'}.
        </p>
      )}
    </>
  )
}

// ---- side panel: what the person has to decide now ----

function Outputs({ step }: { step: AgentStep | undefined }) {
  return (
    <ul className="space-y-2 text-sm">
      {step?.output.map((x, i) => <li key={`${i}-${x}`} className="rounded-md bg-slate-50 px-3 py-2 break-words text-slate-700">{x}</li>)}
    </ul>
  )
}

function Progress({ run, working }: { run: AgentRun | null; working: AgentName }) {
  const total = run?.labels.length ?? 0
  const checked = run?.labels.filter((l) => !UNCHECKED.has(l.status)).length ?? 0
  const text: Record<AgentName, string> = {
    impact: 'Reading the request and checking every label against it',
    writer: 'Checking whether all wording is approved',
    designer: 'Drawing layouts and testing them, up to 3 tries',
    checker: total === 0 ? 'Drafting every affected label' : 'Reading each finished file back: text, symbols, barcode',
    audit: 'Checking the audit trail',
  }
  return (
    <div className={`${PANEL} flex flex-col justify-center gap-4`} role="status">
      <div className="text-2xl font-semibold text-slate-900 [font-stretch:112%]">{text[working]}</div>
      {working === 'checker' && total > 0 && (
        <>
          <div className="text-5xl font-bold text-accent tabular-nums [font-stretch:112%]">{checked} <span className="text-2xl font-normal text-slate-500">of {total} labels checked</span></div>
          <div className="h-2.5 rounded bg-slate-50"><div className="h-full rounded bg-accent transition-[width] duration-300" style={{ width: `${(checked / total) * 100}%` }} /></div>
        </>
      )}
      <div className="text-sm text-slate-500"><Elapsed /></div>
    </div>
  )
}

function Signatures({ run }: { run: AgentRun }) {
  const total = run.labels.length
  const rows: [string, number][] = [
    ['RA signed', run.labels.filter((l) => l.signed_by.includes('RA')).length],
    ['QA signed', run.labels.filter((l) => l.signed_by.includes('QA')).length],
    ['Released', run.labels.filter((l) => l.status === 'RELEASED' || l.status === 'SUPERSEDED').length],
  ]
  return (
    <div className={PANEL}>
      <h3 className="font-semibold text-slate-900">People sign and release, not the agents</h3>
      <p className="mt-1 text-sm text-slate-600">An RA and a different QA person sign each label with their own password. This screen follows them.</p>
      <dl className="mt-4 grid gap-4 sm:grid-cols-3">
        {rows.map(([name, n]) => (
          <div key={name}>
            <div className="flex items-baseline justify-between text-sm">
              <dt className="text-slate-600">{name}</dt>
              <dd className="font-semibold text-slate-900 tabular-nums">{n}/{total}</dd>
            </div>
            <div className="mt-1 h-2 rounded bg-slate-50"><div className="h-full rounded bg-st-released transition-[width] duration-500" style={{ width: `${(n / total) * 100}%` }} /></div>
          </div>
        ))}
      </dl>
    </div>
  )
}

function Strip({ labels, selected, onSelect }: { labels: MapLabel[]; selected: string | undefined; onSelect: (id: string) => void }) {
  return (
    <ul className="flex gap-3 overflow-x-auto pb-2" aria-label="Drafted labels">
      {labels.map((l, i) => (
        <li key={l.variant_id} className="rise shrink-0" style={{ animationDelay: `${Math.min(i, 12) * 60}ms` }}>
          <button
            type="button"
            aria-pressed={selected === l.variant_id}
            onClick={() => onSelect(l.variant_id)}
            className={`w-44 rounded-md border-2 p-1.5 text-left ${selected === l.variant_id ? 'border-accent' : 'border-transparent hover:border-slate-300'}`}
          >
            <img loading="lazy" src={artworkUrl(l.revisionId ?? '')} alt="" className="aspect-[10/7] w-full rounded-sm bg-paper object-contain" />
            <span className="mt-1 block truncate text-xs text-slate-700">{labelName(l)}</span>
            <span className="block truncate font-mono text-[11px] text-slate-500">{l.sku}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

function Details({ step }: { step: AgentStep }) {
  const lines = (title: string, items: string[]) => (
    <div>
      <div className="text-sm text-slate-500">{title}</div>
      <ul className="mt-1 space-y-1 text-sm text-slate-700">{items.map((x, i) => <li key={`${i}-${x}`} className="break-words">{x}</li>)}</ul>
    </div>
  )
  return (
    <div className={PANEL}>
      <h3 className="font-semibold text-slate-900"><span className="capitalize">{step.agent}</span>: {step.summary}</h3>
      <div className="mt-3 grid gap-6 md:grid-cols-2">
        {lines('What it got', step.input)}
        {lines('What it made', step.output)}
      </div>
      <p className="mt-3 text-sm text-violet-700">Done by: {step.by}</p>
    </div>
  )
}

// ---- the screen ----

export function AgentRunView() {
  const { me } = useSession()
  const engineer = me?.role === 'ENGINEER'
  const signedIn = me !== null
  const [runs, setRuns] = useState<AgentRunRow[]>([])
  const [run, setRun] = useState<AgentRun | null>(null)
  const [shown, setShown] = useState(0)
  const [working, setWorking] = useState<AgentName | null>(null)
  const [composing, setComposing] = useState(false)
  const [chosenAgent, setChosenAgent] = useState<AgentName | null>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const [variants, setVariants] = useState<Variant[]>([])
  const [impact, setImpact] = useState<ImpactResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [play] = useState(() => hashParam('play') !== null) // just started on Mission Control

  const refreshList = useCallback(() => {
    fetchRuns().then((r) => setRuns(r.runs)).catch(() => undefined)
  }, [])

  /** Show a run. `from`: how many of its steps are on screen at once; the rest follow one by one. */
  const open = useCallback((r: AgentRun, from: number) => {
    setRun(r)
    setShown(from)
    setChosenAgent(null)
    setError(null)
    localStorage.setItem(LAST_RUN, r.id)
  }, [])

  useEffect(() => {
    fetchVariants().then(setVariants).catch(() => undefined)
  }, [])
  useEffect(() => {
    if (!signedIn) return
    refreshList()
    // Coming back from the Wording Assistant or the review: the same run, with today's state.
    const last = localStorage.getItem(LAST_RUN)
    if (!last) return
    if (play) window.history.replaceState(null, '', '#agents')
    fetchRun(last).then((r) => open(r, play ? 0 : r.steps.length)).catch(() => undefined)
  }, [signedIn, refreshList, open, play])

  const total = run?.steps.length ?? 0
  const settled = run !== null && working === null && shown >= total
  useEffect(() => {
    if (working !== null || shown >= total) return
    const t = setTimeout(() => setShown((n) => n + 1), shown === 0 ? 250 : STEP_MS)
    return () => clearTimeout(t)
  }, [shown, total, working])

  const changeId = run?.change_id ?? null
  useEffect(() => {
    if (!changeId) return
    let active = true
    fetchImpact(changeId).then((i) => { if (active) setImpact(i) }).catch(() => undefined)
    return () => { active = false }
  }, [changeId])

  // While the labels are checked, and later while people sign, follow what the server saved.
  const runId = run?.id ?? null
  const follow = working === 'checker' ? 450 : settled && run.stage === 'WAITING_SIGNATURES' ? 4000 : null
  useEffect(() => {
    if (!runId || follow === null) return
    let active = true
    const t = setInterval(() => {
      if (document.hidden) return
      fetchRun(runId)
        .then((r) => { if (active) setRun((now) => (now?.id === r.id ? { ...now, labels: r.labels } : now)) })
        .catch(() => undefined)
    }, follow)
    return () => {
      active = false
      clearInterval(t)
    }
  }, [runId, follow])

  const act = (agent: AgentName, from: number, work: Promise<AgentRun>) => {
    setWorking(agent)
    setError(null)
    window.scrollTo({ top: 0 }) // the agents are at the top
    work
      .then((r) => open(r, from))
      .catch((e: unknown) => setError(String(e).replace('Error: ', '')))
      .finally(() => {
        setWorking(null)
        refreshList()
      })
  }
  const start = (text: string, wish: string) => {
    if (!text.trim() || working || !engineer) return
    setRun(null)
    setShown(0)
    setPicked(null)
    setComposing(false)
    act('impact', 0, startRun(text, wish))
  }

  const current = impact && impact.change_id === changeId ? impact : null
  const affected = useMemo(() => new Set(current && shown > 0 ? current.affected.map((v) => v.variant_id) : []), [current, shown])
  const product = run?.change?.product_id
  const labels = useMemo<MapLabel[]>(() => {
    const drafts = new Map(run?.labels.map((l) => [l.variant_id, l]))
    return variants
      .filter((v) => !product || v.sku.startsWith(product))
      .map((v) => {
        const d = drafts.get(v.variant_id)
        return {
          ...v,
          state: d ? stateOf(d.status) : affected.has(v.variant_id) ? 'affected' : 'baseline',
          status: d?.status ?? null,
          revisionId: d?.revision_id ?? null,
        }
      })
  }, [variants, run, affected, product])
  const drafted = labels.filter((l) => l.revisionId)
  const selected = drafted.find((l) => l.variant_id === picked) ?? drafted.find((l) => l.variant_id === run?.layout?.variant_id) ?? drafted[0]
  const steps = run?.steps.slice(0, shown) ?? []
  const detail = steps.find((s) => s.agent === chosenAgent) ?? steps.at(-1)
  const choosing = settled && run.stage === 'WAITING_LAYOUT'
  const busy = working !== null
  const released = settled && run.stage === 'WAITING_SIGNATURES' && run.labels.length > 0 && run.labels.every((l) => l.status === 'RELEASED' || l.status === 'SUPERSEDED')

  const decision = (): ReactNode => {
    if (!run) return null
    const rows = run.change?.rows ?? []
    if (run.stage === 'WAITING_CONFIRM')
      return (
        <div className={`${PANEL} rise flex flex-col gap-5`}>
          {rows.map((r) => <BeforeAfter key={r.fact} row={r} />)}
          {current && <OnTheLabels impact={current} />}
          <div className="mt-auto">
            <p className="mb-3 text-sm text-slate-600">Compare the values and the marked labels. Nothing has changed yet.</p>
            <button type="button" className={BUTTON} disabled={!engineer} onClick={() => act('designer', 2, continueRun(run))}>These values are right: confirm the change</button>
          </div>
        </div>
      )
    if (run.stage === 'WAITING_LAYOUT')
      return (
        <div className={`${PANEL} rise flex flex-col gap-5`}>
          {rows.map((r) => <BeforeAfter key={r.fact} row={r} />)}
          {current && <OnTheLabels impact={current} />}
        </div>
      )
    if (run.stage === 'WAITING_WORDING')
      return (
        <div className={`${PANEL} rise flex flex-col gap-5`}>
          {rows.map((r) => <BeforeAfter key={r.fact} row={r} />)}
          <div>
            <h3 className="mb-2 font-semibold text-slate-900">New wording is needed first</h3>
            <Outputs step={run.steps.find((s) => s.agent === 'writer')} />
          </div>
          <div className="mt-auto space-y-3">
            <p className="text-sm text-slate-600">An engineer adopts the text and an RA approves it. Then this run continues.</p>
            <div className="flex flex-wrap gap-2">
              <a href="#wording" className={BUTTON}>Open the Wording Assistant</a>
              <button type="button" className="rounded-md border border-slate-300 px-4 py-2 disabled:opacity-50" disabled={!engineer} onClick={() => act('writer', 1, continueRun(run))}>Wording is approved: continue</button>
            </div>
          </div>
        </div>
      )
    if (run.stage === 'STOPPED') {
      const stop = run.steps.find((s) => s.result === 'STOPPED')
      return (
        <div className="rise space-y-3 rounded-lg border border-red-300 bg-red-50 p-5">
          <h3 className="text-xl font-semibold text-slate-900">{stop?.summary ?? 'The run stopped'}</h3>
          <Outputs step={stop} />
          <button type="button" className={BUTTON} onClick={() => setComposing(true)}>Write another request</button>
        </div>
      )
    }
    return null
  }

  const layouts = (r: AgentRun): ReactNode => (
    <div className={`${PANEL} rise space-y-4`}>
      <div>
        <h3 className="text-xl font-semibold text-slate-900">{r.layout ? 'Choose the layout' : 'Every label keeps the standard layout'}</h3>
        {r.layout && (
          <p className="mt-1 max-w-[80ch] text-sm text-slate-600">
            For <span className="font-mono text-slate-900">{r.layout.variant_id}</span>, the affected label with the smallest text. A layout moves elements;
            it cannot change what the label says. The other labels keep the standard layout.
          </p>
        )}
      </div>
      {r.layout ? (
        <>
          <ul className="grid gap-4 grid-cols-[repeat(auto-fit,minmax(min(19rem,100%),1fr))]">
            {r.layout.options.filter((o) => o.accepted).map((o) => (
              <OptionCard
                key={o.no}
                suggestion={r.layout!}
                option={o}
                standard={r.layout!.options[0]}
                disabled={!engineer}
                useText="Use this layout, draft all labels"
                onUse={() => act('checker', 3, continueRun(r, o.no))}
              />
            ))}
          </ul>
          <Tries s={r.layout} />
        </>
      ) : (
        <button type="button" className={BUTTON} disabled={!engineer} onClick={() => act('checker', 3, continueRun(r))}>Draft all labels</button>
      )}
    </div>
  )

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <h2>{run ? `“${run.request}”` : 'Agent Run'}</h2>
          <p className="mt-1 text-sm text-slate-600">
            {run
              ? <>Started by {run.created_by} · {busy ? 'working' : released ? 'signed and released by people' : settled ? STAGE[run.stage] : 'showing the steps'}</>
              : 'AI reads, writes and designs. Fixed checks decide what may be used. The run stops wherever a person must decide.'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          {runs.length > 0 && (
            <select
              aria-label="Earlier runs"
              value={run?.id ?? ''}
              disabled={busy}
              onChange={(e) => { if (e.target.value) fetchRun(e.target.value).then((r) => { setPicked(null); setComposing(false); open(r, r.steps.length) }).catch((err: unknown) => setError(String(err))) }}
              className="w-56 rounded-md border border-slate-300 px-2 py-2"
            >
              <option value="">Earlier runs</option>
              {runs.map((r) => <option key={r.id} value={r.id}>{r.request.slice(0, 70)} · {STAGE[r.stage]}</option>)}
            </select>
          )}
          {run && !composing && <button type="button" disabled={busy} onClick={() => setComposing(true)} className="rounded-md border border-slate-300 px-4 py-2 hover:border-accent hover:text-accent disabled:opacity-50">New request</button>}
        </div>
      </div>

      {(composing || (!run && !busy)) && <Composer busy={busy} engineer={engineer} onStart={start} onCancel={run ? () => setComposing(false) : undefined} />}
      {error && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          <span>{error}</span>
          {run && error.startsWith('IMPACT_CHANGED') && <button type="button" className={BUTTON} onClick={() => start(run.request, run.wish)}>Run this request again</button>}
          {error.startsWith('CHANGE_IN_FLIGHT') && <a href="#review" className={BUTTON}>Open Review &amp; Evidence</a>}
        </div>
      )}

      <div className="py-2">
        <AgentPipeline run={run} shown={shown} working={working} chosen={run ? (detail?.agent ?? null) : null} onChoose={setChosenAgent} />
      </div>

      {choosing && layouts(run)}

      {(run || busy) && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          <div className={PANEL}>
            <h3 className="mb-4 font-semibold text-slate-900">{affected.size > 0 && current ? <><span className="text-3xl font-bold text-accent [font-stretch:112%]">{affected.size}</span> of {current.variant_count} labels must change</> : 'Labels of this product'}</h3>
            <LabelMap labels={labels} selected={selected?.variant_id ?? null} onSelect={setPicked} highlight={affected.size > 0 ? affected : null} scores={null} busy={busy} />
          </div>
          {working ? <Progress key={working} run={run} working={working} /> : settled && selected ? <LabelPreview key={selected.revisionId} label={selected} /> : settled ? decision() : (
            <div className={`${PANEL} flex flex-col justify-center`} role="status">
              {steps.length > 0 && (
                <div key={steps.length} className="rise">
                  <div className="text-sm text-accent capitalize">{steps.at(-1)?.agent}</div>
                  <div className="mt-1 text-2xl font-semibold text-slate-900 [font-stretch:112%]">{steps.at(-1)?.summary}</div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {settled && run.stage === 'STOPPED' && selected && decision()}
      {settled && drafted.length > 0 && <Strip labels={drafted} selected={selected?.variant_id} onSelect={setPicked} />}
      {settled && run.stage === 'WAITING_SIGNATURES' && <Signatures run={run} />}
      {detail && !busy && <Details step={detail} />}
      {run && <p className="text-xs text-slate-500">{run.notice} <span className="font-mono">{run.id}</span></p>}
    </section>
  )
}
