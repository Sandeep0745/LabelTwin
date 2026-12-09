// Mission Control: ask for a change, see every label at once, and what waits for a person.
// Every number and cell is read from the API; nothing here is mocked.
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { LAST_RUN, startRun } from '../api/agentRuns'
import { fetchRun, fetchRuns, type Rate, type RunDetail } from '../api/benchmarks'
import { verifyChain, type ChainCheck } from '../api/governance'
import { fetchLabels, fetchVariants } from '../api/labels'
import { fetchReleaseRisk } from '../api/releaseRisk'
import { fetchWatch, type SourceAlert, type WatchState } from '../api/sources'
import { LabelMap } from '../components/LabelMap'
import { LabelPreview } from '../components/LabelPreview'
import { MicButton } from '../components/MicButton'
import { mapLabels, type MapLabel } from '../components/label-state'
import { useSession } from '../components/session-context'

const EXAMPLES = [
  'The 20 cm triple lumen catheter now has a shelf life of 30 months',
  'All catheters are now sterilised by radiation instead of ethylene oxide',
]
const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'

function Ask({ busy, setBusy }: { busy: boolean; setBusy: (b: boolean) => void }) {
  const { me } = useSession()
  const engineer = me?.role === 'ENGINEER'
  const [text, setText] = useState('')
  const [error, setError] = useState<string | null>(null)

  const start = () => {
    if (!text.trim() || busy || !engineer) return
    setBusy(true)
    setError(null)
    startRun(text, '')
      .then((run) => {
        localStorage.setItem(LAST_RUN, run.id)
        window.location.hash = 'agents?play=1'
      })
      .catch((e: unknown) => setError(String(e).replace('Error: ', '')))
      .finally(() => setBusy(false))
  }

  return (
    <div>
      <h2>What changed about the product?</h2>
      <p className="mt-1 text-sm text-slate-600">
        Say it in one sentence. Five agents find every affected label, draft it and check it. People decide, sign and release.
      </p>
      <form
        className="mt-4 flex flex-wrap items-stretch gap-2 rounded-lg border border-slate-300 bg-slate-50 p-2 focus-within:border-accent"
        onSubmit={(e) => {
          e.preventDefault()
          start()
        }}
      >
        <input
          aria-label="What changed about the product?"
          value={text}
          maxLength={500}
          onChange={(e) => setText(e.target.value)}
          placeholder="Describe the change in one sentence"
          className="min-w-[16rem] flex-1 px-3 py-2 text-lg text-slate-900 outline-none"
        />
        <MicButton disabled={busy || !engineer} onText={(said) => setText((t) => `${t} ${said}`.trim().slice(0, 500))} />
        <button type="submit" disabled={busy || !engineer || !text.trim()} className="rounded-md bg-slate-900 px-5 py-2 font-semibold text-white disabled:opacity-40">
          {busy ? 'Finding affected labels…' : 'Start run'}
        </button>
      </form>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {EXAMPLES.map((x) => (
          <button key={x} type="button" onClick={() => setText(x)} className="text-left text-slate-600 underline decoration-slate-300 underline-offset-4 hover:text-accent">
            {x}
          </button>
        ))}
      </div>
      {!engineer && <p className="mt-2 text-sm text-amber-800">{me ? 'Only an engineer can start a run.' : 'Sign in as engineer (top right) to start a run.'}</p>}
      {error && <p role="alert" className="mt-2 text-sm text-red-800">{error}</p>}
    </div>
  )
}

function Stat({ value, label, href }: { value: ReactNode; label: string; href: string }) {
  return (
    <a href={href} className="group min-w-[8rem] flex-1 border-l border-slate-200 pl-4">
      <dd className="text-3xl font-semibold text-slate-900 [font-stretch:112%] group-hover:text-accent">{value}</dd>
      <dt className="text-xs text-slate-600">{label}</dt>
    </a>
  )
}

function Alerts({ watch, chosen, onChoose }: { watch: WatchState | null; chosen: string | null; onChoose: (a: SourceAlert | null) => void }) {
  const { me } = useSession()
  const open = watch?.alerts.filter((a) => a.acknowledged_at === null) ?? []
  return (
    <div className={PANEL}>
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-semibold text-slate-900">Regulation changes to review</h3>
        <a href="#sources" className="text-sm text-slate-600 underline decoration-slate-300 underline-offset-4 hover:text-accent">Regulation Watch</a>
      </div>
      {!me && <p className="mt-3 text-sm text-slate-600">Sign in to see open alerts.</p>}
      {me && watch && open.length === 0 && <p className="mt-3 text-sm text-slate-600">No open alerts. The law texts our rules cite have not changed.</p>}
      <ul className="mt-3 space-y-2">
        {open.map((a) => (
          <li key={a.id}>
            <button
              type="button"
              aria-pressed={chosen === a.id}
              onClick={() => onChoose(chosen === a.id ? null : a)}
              className={`w-full rounded-md border px-4 py-3 text-left hover:border-accent ${chosen === a.id ? 'border-accent bg-slate-100' : 'border-slate-200 bg-slate-50'}`}
            >
              <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="font-semibold text-slate-900">{a.clauses.join(', ')}</span>
                <span className="font-mono text-xs text-slate-500">{a.source}</span>
                {a.provenance === 'SIMULATED' && <span className="rounded bg-fuchsia-100 px-1.5 py-0.5 text-xs text-fuchsia-800">Simulated text, not law</span>}
              </span>
              <span className="mt-0.5 block text-sm text-slate-600">
                {a.labels.length} labels and {a.rules.length} {a.rules.length === 1 ? 'rule' : 'rules'} to review.{' '}
                {chosen === a.id ? 'Shown on the map.' : 'Show on the map.'}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

const PROOF: { title: string; part: 'T1' | 'T2'; ours: string; usual: string; usualName: string }[] = [
  { title: 'Affected labels found', part: 'T2', ours: 'variant_recall_F', usual: 'variant_recall_B2', usualName: 'Searching old labels' },
  { title: 'Seeded artwork faults caught', part: 'T1', ours: 'F_label_blocking_recall', usual: 'B1_flag_recall', usualName: 'Artwork comparison' },
]

function Bar({ name, rate, ours }: { name: string; rate: Rate; ours: boolean }) {
  return (
    <div className="grid grid-cols-[9.5rem_1fr_4.5rem] items-center gap-3 text-sm">
      <span className={ours ? 'text-slate-900' : 'text-slate-600'}>{name}</span>
      <span className="h-2.5 rounded-r bg-slate-50">
        <span className={`block h-full rounded-r ${ours ? 'bg-accent' : 'bg-slate-400'}`} style={{ width: `${(rate.x / rate.n) * 100}%` }} />
      </span>
      <span className={`text-right tabular-nums ${ours ? 'font-semibold text-slate-900' : 'text-slate-600'}`}>{rate.x}/{rate.n}</span>
    </div>
  )
}

function Proof({ run }: { run: RunDetail | null }) {
  return (
    <div className={PANEL}>
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-semibold text-slate-900">Measured against the usual way</h3>
        <a href="#benchmarks" className="text-sm text-slate-600 underline decoration-slate-300 underline-offset-4 hover:text-accent">All results</a>
      </div>
      <div className="mt-3 space-y-4">
        {PROOF.map((p) => {
          const set = run?.summary?.[p.part] as Record<string, Rate> | undefined
          const ours = set?.[p.ours]
          const usual = set?.[p.usual]
          if (!ours || !usual) return null
          return (
            <div key={p.title} className="space-y-1.5">
              <div className="text-xs text-slate-500">{p.title}</div>
              <Bar name="VariantSafe" rate={ours} ours />
              <Bar name={p.usualName} rate={usual} ours={false} />
            </div>
          )
        })}
      </div>
      <p className="mt-4 text-xs text-slate-500">
        {run ? `Pre-registered run of ${run.started_utc?.slice(0, 10) ?? run.run_id.slice(0, 8)} on one synthetic product family.` : 'No pre-registered run found.'}
      </p>
    </div>
  )
}

export function Home() {
  const { me } = useSession()
  const signedIn = me !== null
  const [labels, setLabels] = useState<MapLabel[]>([])
  const [picked, setPicked] = useState<string | null>(null)
  const [watch, setWatch] = useState<WatchState | null>(null)
  const [chain, setChain] = useState<ChainCheck | null>(null)
  const [scores, setScores] = useState<Map<string, number> | null>(null)
  const [lens, setLens] = useState<'state' | 'risk'>('state')
  const [alert, setAlert] = useState<SourceAlert | null>(null)
  const [run, setRun] = useState<RunDetail | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([fetchVariants(), fetchLabels(200)])
      .then(([v, l]) => setLabels(mapLabels(v, l)))
      .catch((e: unknown) => setError(String(e).replace('Error: ', '')))
    fetchRuns()
      .then((rs) => rs.find((r) => r.kind === 'PRE_REGISTERED'))
      .then((r) => (r ? fetchRun(r.run_id).then(setRun) : undefined))
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    if (!signedIn) return
    let active = true
    fetchWatch().then((w) => { if (active) setWatch(w) }).catch(() => undefined)
    verifyChain().then((c) => { if (active) setChain(c) }).catch(() => undefined)
    return () => { active = false }
  }, [signedIn])

  // Scoring every label takes the API a few seconds, so it runs only when someone asks for it.
  const showRisk = () => {
    setLens('risk')
    if (scores) return
    fetchReleaseRisk()
      .then((r) => setScores(new Map(r.variants.map((v) => [v.variant_id, v.score]))))
      .catch((e: unknown) => {
        setLens('state')
        setError(String(e).replace('Error: ', ''))
      })
  }

  const highlight = useMemo(() => (signedIn && alert ? new Set(alert.labels) : null), [signedIn, alert])
  // Without a click, show the newest label that has artwork.
  const selected = labels.find((l) => l.variant_id === picked) ?? labels.find((l) => l.revisionId) ?? labels[0]
  const waiting = labels.filter((l) => l.state === 'waiting').length
  const risk = signedIn && lens === 'risk' ? scores : null
  const tab = (id: 'state' | 'risk', text: string, onClick: () => void, disabled = false) => (
    <button
      type="button"
      aria-pressed={lens === id}
      disabled={disabled}
      onClick={onClick}
      className={`rounded px-3 py-1 text-sm disabled:opacity-40 ${lens === id ? 'bg-slate-100 font-semibold text-slate-900' : 'text-slate-600 hover:text-slate-900'}`}
    >
      {text}
    </button>
  )

  return (
    <section className="space-y-6">
      <div className="grid grid-cols-1 items-end gap-8 xl:grid-cols-[minmax(0,2.3fr)_minmax(0,1fr)]">
        <Ask busy={busy} setBusy={setBusy} />
        <dl className="flex flex-wrap gap-y-5 xl:grid xl:grid-cols-2">
          <Stat value={labels.length || '…'} label="label variants watched" href="#risk" />
          <Stat value={labels.length ? waiting : '…'} label="waiting for a person" href="#review" />
          <Stat value={signedIn && watch ? watch.open_alerts : '–'} label={signedIn ? 'regulation alerts open' : 'regulation alerts (sign in)'} href="#sources" />
          <Stat
            value={signedIn && chain ? (chain.ok ? chain.events_checked : 'Broken') : '–'}
            label={!signedIn ? 'audit events (sign in)' : chain && !chain.ok ? 'audit trail: open Review' : 'audit events, chain intact'}
            href="#review"
          />
        </dl>
      </div>

      {error && <div role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">Could not load this: {error}</div>}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className={PANEL}>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-slate-900">Every label, right now</h3>
            <div className="flex rounded-md bg-slate-50 p-0.5">
              {tab('state', 'State', () => setLens('state'))}
              {tab('risk', lens === 'risk' && !scores ? 'Scoring…' : 'Release risk', showRisk, !signedIn)}
            </div>
          </div>
          <LabelMap labels={labels} selected={selected?.variant_id ?? null} onSelect={setPicked} highlight={highlight} scores={risk} busy={busy || (lens === 'risk' && !scores)} />
        </div>
        {selected && <LabelPreview key={selected.revisionId ?? selected.variant_id} label={selected} />}
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Alerts watch={signedIn ? watch : null} chosen={alert?.id ?? null} onChoose={setAlert} />
        <Proof run={run} />
      </div>
    </section>
  )
}
