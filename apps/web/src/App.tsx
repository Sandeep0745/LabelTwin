import { useEffect, useState, type ReactNode } from 'react'
import { fetchHealth, type HealthState } from './api/health'
import { AlertPill } from './components/AlertPill'
import { Logo } from './components/Logo'
import { SafetyBanner } from './components/SafetyBanner'
import { SessionBox, SessionProvider } from './components/Session'
import { AgentRunView } from './views/AgentRun'
import { AiLab } from './views/AiLab'
import { ArtworkCompare } from './views/ArtworkCompare'
import { BenchmarkDashboard } from './views/BenchmarkDashboard'
import { ChangeForecast } from './views/ChangeForecast'
import { ComplianceCheck } from './views/ComplianceCheck'
import { Home } from './views/Home'
import { ImpactWorkspace } from './views/ImpactWorkspace'
import { LabelStudio } from './views/LabelStudio'
import { LineCheck } from './views/LineCheck'
import { LiveScanner } from './views/LiveScanner'
import { ReleaseRisk } from './views/ReleaseRisk'
import { ReviewEvidence } from './views/ReviewEvidence'
import { RegulationWatch } from './views/RegulationWatch'
import { SystemStatus } from './views/SystemStatus'
import { TranslationCheck } from './views/TranslationCheck'
import { ValidationView } from './views/ValidationView'
import { WordingAssistant } from './views/WordingAssistant'
import { GROUPS, VIEWS } from './views/registry'

const SCREENS: Record<string, () => ReactNode> = {
  agents: AgentRunView,
  impact: ImpactWorkspace,
  studio: LabelStudio,
  validation: ValidationView,
  review: ReviewEvidence,
  check: ComplianceCheck,
  compare: ArtworkCompare,
  translations: TranslationCheck,
  sources: RegulationWatch,
  risk: ReleaseRisk,
  forecast: ChangeForecast,
  wording: WordingAssistant,
  ai: AiLab,
  benchmarks: BenchmarkDashboard,
  line: LineCheck,
  scan: LiveScanner,
}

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

function SystemLink({ health }: { health: HealthState }) {
  const [label, dot] =
    health.kind === 'loading'
      ? ['Checking the system…', 'bg-slate-400']
      : health.kind === 'down'
        ? ['API unreachable', 'bg-st-blocked']
        : health.data.status === 'ok'
          ? [health.data.ai_requests_enabled ? 'System ok · AI requests on' : 'System ok · AI requests off', 'bg-st-released']
          : ['System degraded', 'bg-st-waiting']
  return (
    <a href="#status" className="flex items-center gap-2 rounded-md px-3 py-2 text-xs text-slate-500 hover:bg-white hover:text-slate-900">
      <span className={`h-2 w-2 rounded-full ${dot}`} />
      {label}
    </a>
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
  const [menu, setMenu] = useState(false)
  const Screen = SCREENS[hash]
  const here = Screen || hash === 'status' ? hash : ''

  const item = (id: string, label: string) => (
    <a
      key={id || 'home'}
      href={`#${id}`}
      aria-current={here === id ? 'page' : undefined}
      onClick={() => setMenu(false)}
      className={`block rounded-md px-3 py-1.5 text-sm transition-colors ${
        here === id ? 'bg-slate-100 font-semibold text-accent' : 'text-slate-700 hover:bg-white hover:text-slate-900'
      }`}
    >
      {label}
    </a>
  )

  return (
    <div className="flex min-h-screen">
      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-60 flex-col overflow-y-auto border-r border-slate-100 bg-rail px-3 pb-3 transition-transform lg:sticky lg:top-0 lg:h-screen lg:shrink-0 lg:translate-x-0 ${
          menu ? 'translate-x-0' : 'invisible -translate-x-full lg:visible'
        }`}
      >
        <a href="#" onClick={() => setMenu(false)} className="flex h-16 shrink-0 items-center gap-3 px-3">
          <Logo />
          <div>
            <h1 className="text-base leading-tight font-bold text-slate-900 [font-stretch:112%]">VariantSafe</h1>
            <div className="text-xs text-slate-500">Medical device labeling</div>
          </div>
        </a>
        <nav aria-label="Screens" className="flex-1 space-y-4 pt-2">
          <div className="space-y-0.5">
            {item('', 'Mission Control')}
            {VIEWS.filter((v) => v.group === null).map((v) => item(v.id, v.title))}
          </div>
          {GROUPS.map((g) => (
            <div key={g} className="space-y-0.5">
              <div className="px-3 pb-1 text-xs text-slate-500">{g}</div>
              {VIEWS.filter((v) => v.group === g).map((v) => item(v.id, v.title))}
            </div>
          ))}
        </nav>
        <div className="pt-3">
          <SystemLink health={health} />
        </div>
      </aside>
      {menu && <button type="button" aria-label="Close menu" onClick={() => setMenu(false)} className="fixed inset-0 z-20 bg-rail/70 lg:hidden" />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex min-h-14 flex-wrap items-center gap-3 border-b border-slate-100 bg-ground/90 px-4 py-2 backdrop-blur lg:px-8">
          <button type="button" aria-expanded={menu} onClick={() => setMenu(true)} className="rounded-md border border-slate-300 px-3 py-1.5 text-sm lg:hidden">
            Menu
          </button>
          <div className="ml-auto flex flex-wrap items-center justify-end gap-3">
            <AlertPill />
            <SessionBox />
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1480px] flex-1 px-4 py-6 lg:px-8">
          {health.kind === 'down' && (
            <div className="mb-6 rounded-md border border-red-300 bg-red-50 p-4 text-sm text-red-800">
              Can’t reach the API. Start it with <code className="font-mono">python scripts/dev.py api</code>, then reload this page.
            </div>
          )}
          {Screen ? <Screen /> : hash === 'status' ? <SystemStatus health={health} /> : <Home />}
        </main>
        <div className="sticky bottom-0 z-10">
          <SafetyBanner />
        </div>
      </div>
    </div>
  )
}
