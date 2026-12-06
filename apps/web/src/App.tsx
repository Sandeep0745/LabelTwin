import { useEffect, useState } from 'react'
import { fetchHealth, type Health } from './api/health'
import { SafetyBanner } from './components/SafetyBanner'
import { SessionBox, SessionProvider } from './components/Session'
import { StatusBadge } from './components/StatusBadge'
import { ImpactWorkspace } from './views/ImpactWorkspace'
import { LabelStudio } from './views/LabelStudio'
import { AiLab } from './views/AiLab'
import { ComplianceCheck } from './views/ComplianceCheck'
import { ArtworkCompare } from './views/ArtworkCompare'
import { TranslationCheck } from './views/TranslationCheck'
import { SourceRecheck } from './views/SourceRecheck'
import { ReleaseRisk } from './views/ReleaseRisk'
import { WordingAssistant } from './views/WordingAssistant'
import { BenchmarkDashboard } from './views/BenchmarkDashboard'
import { LineCheck } from './views/LineCheck'
import { ReviewEvidence } from './views/ReviewEvidence'
import { ValidationView } from './views/ValidationView'
import { VIEWS, type ViewDef } from './views/registry'

type HealthState =
  | { kind: 'loading' }
  | { kind: 'ok'; data: Health }
  | { kind: 'down'; error: string }

function useHash(): string {
  // '#studio?rev=…' -> 'studio'; views read their own parameters
  const read = () => window.location.hash.slice(1).split('?')[0] ?? ''
  const [hash, setHash] = useState(read)
  useEffect(() => {
    const onChange = () => setHash(read())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return hash
}

function useHealth(): HealthState {
  const [state, setState] = useState<HealthState>({ kind: 'loading' })
  useEffect(() => {
    const ctrl = new AbortController()
    fetchHealth(ctrl.signal)
      .then((data) => setState({ kind: 'ok', data }))
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setState({ kind: 'down', error: String(e) })
      })
    return () => ctrl.abort()
  }, [])
  return state
}

function ApiPill({ health }: { health: HealthState }) {
  const [label, cls] =
    health.kind === 'loading'
      ? ['API: checking…', 'bg-slate-100 text-slate-600']
      : health.kind === 'down'
        ? ['API: unreachable', 'bg-red-100 text-red-800']
        : health.data.status === 'ok'
          ? ['API: ok', 'bg-emerald-100 text-emerald-800']
          : ['API: degraded', 'bg-amber-100 text-amber-800']
  return <span className={`rounded-full px-3 py-1 text-xs font-medium ${cls}`}>{label}</span>
}

function StatusView({ health }: { health: HealthState }) {
  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">System status</h2>
        <p className="text-sm text-slate-600">
          Data, rules, compiler, change impact, label rendering, verification, sign-offs, release gate, audit ledger, evidence packs and the benchmark are built. Rules and phrases carry AI-provisional review; demo accounts are simulated.
        </p>
      </div>

      {health.kind === 'down' && (
        <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          Can’t reach the API. Start it with{' '}
          <code className="font-mono">python scripts/dev.py api</code>.
        </div>
      )}

      {health.kind === 'ok' && (
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 rounded-md border border-slate-200 bg-white p-4 text-sm sm:grid-cols-3">
          {[
            ['API version', health.data.version],
            ['Environment', health.data.app_env],
            ['Database', `${health.data.database.dialect} · ${health.data.database.status}`],
            ['Schema revision', health.data.database.schema_revision ?? 'not migrated'],
            ['AI requests', health.data.ai_requests_enabled ? 'enabled' : 'off (templates only)'],
            ['Data mode', health.data.demo_data_only ? 'synthetic/public only' : 'UNRESTRICTED'],
          ].map(([k, v]) => (
            <div key={k}>
              <dt className="text-slate-500">{k}</dt>
              <dd className="font-medium text-slate-900">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Views ({VIEWS.length})</h3>
        <ul className="grid gap-3 sm:grid-cols-2">
          {VIEWS.map((v) => (
            <li key={v.id}>
              <a
                href={`#${v.id}`}
                className="block rounded-md border border-slate-200 bg-white p-4 hover:border-slate-400"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-slate-900">{v.title}</span>
                  <StatusBadge state={v.state} />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {v.persona} · {v.requirement}
                </p>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

function PlannedView({ view }: { view: ViewDef }) {
  return (
    <section className="space-y-3">
      <div className="flex items-center gap-3">
        <h2 className="text-lg font-semibold text-slate-900">{view.title}</h2>
        <StatusBadge state={view.state} />
      </div>
      <p className="text-sm text-slate-500">
        For: {view.persona} · {view.requirement}
      </p>
      <div className="rounded-md border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-700">
        <p>{view.purpose}</p>
        <p className="mt-3 text-slate-500">Not built yet. Planned for {view.phase}.</p>
      </div>
    </section>
  )
}

export default function App() {
  return (
    <SessionProvider>
      <Shell />
    </SessionProvider>
  )
}

function Shell() {
  const hash = useHash()
  const health = useHealth()
  const active = VIEWS.find((v) => v.id === hash)

  const navItem = (id: string, label: string) => {
    const on = (id === '' && !active) || active?.id === id
    return (
      <a
        key={id || 'status'}
        href={`#${id}`}
        className={`block rounded px-3 py-2 text-sm ${
          on ? 'bg-slate-900 text-white' : 'text-slate-700 hover:bg-slate-200'
        }`}
      >
        {label}
      </a>
    )
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <SafetyBanner />
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
        <h1 className="text-base font-semibold text-slate-900">
          VariantSafe <span className="font-normal text-slate-500">· medical device labeling</span>
        </h1>
        <div className="flex items-center gap-3">
          <SessionBox />
          <ApiPill health={health} />
        </div>
      </header>
      <div className="mx-auto flex max-w-6xl gap-6 px-6 py-6">
        <nav className="w-52 shrink-0 space-y-1">
          {navItem('', 'System status')}
          {VIEWS.map((v) => navItem(v.id, v.title))}
        </nav>
        <main className="min-w-0 flex-1">
          {active?.id === 'impact' ? (
            <ImpactWorkspace />
          ) : active?.id === 'studio' ? (
            <LabelStudio />
          ) : active?.id === 'validation' ? (
            <ValidationView />
          ) : active?.id === 'review' ? (
            <ReviewEvidence />
          ) : active?.id === 'check' ? (
            <ComplianceCheck />
          ) : active?.id === 'compare' ? (
            <ArtworkCompare />
          ) : active?.id === 'translations' ? (
            <TranslationCheck />
          ) : active?.id === 'sources' ? (
            <SourceRecheck />
          ) : active?.id === 'risk' ? (
            <ReleaseRisk />
          ) : active?.id === 'wording' ? (
            <WordingAssistant />
          ) : active?.id === 'ai' ? (
            <AiLab />
          ) : active?.id === 'benchmarks' ? (
            <BenchmarkDashboard />
          ) : active?.id === 'line' ? (
            <LineCheck />
          ) : active ? (
            <PlannedView view={active} />
          ) : (
            <StatusView health={health} />
          )}
        </main>
      </div>
    </div>
  )
}
