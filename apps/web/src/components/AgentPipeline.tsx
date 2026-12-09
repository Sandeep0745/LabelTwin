// The five agents in their fixed order and the people between them. Round: a program step. Square:
// a person. A station turns only while the server is really working on that step.
import type { ReactNode } from 'react'
import type { AgentName, AgentRun, AgentStep } from '../api/agentRuns'

const AGENTS: { id: AgentName; title: string; job: string; icon: ReactNode }[] = [
  { id: 'impact', title: 'Impact', job: 'Finds every label that must change', icon: <><circle cx="12" cy="12" r="2.2" /><path d="M12 3.5v3M12 17.5v3M3.5 12h3M17.5 12h3" /><circle cx="12" cy="12" r="5.6" /></> },
  { id: 'writer', title: 'Writer', job: 'Drafts wording that is missing', icon: <path d="M4.5 19.5 6 14.5 15.5 5l3.5 3.5L9.5 18zM13.5 7l3.5 3.5" /> },
  { id: 'designer', title: 'Designer', job: 'Proposes layouts and repairs them', icon: <path d="M4.5 5h15v14h-15zM4.5 10h15M13 10v9" /> },
  { id: 'checker', title: 'Checker', job: 'Reads every finished label back', icon: <path d="M4 8.5V4h4.500M15.500 4H20v4.500M20 15.500V20h-4.500M8.500 20H4v-4.500M8 12.200l2.800 2.800 5.200-5.600" /> },
  { id: 'audit', title: 'Audit', job: 'Checks the tamper-evident trail', icon: <path d="M9.500 14.500 14.500 9.500M8 11l-2.300 2.300a3.300 3.300 0 0 0 4.700 4.700L12.700 15.700M11.300 8.300 13.600 6a3.300 3.300 0 0 1 4.700 4.700L16 13" /> },
]
const PERSON = <><circle cx="12" cy="8" r="3.4" /><path d="M5 19.500c.8-4 3.400-6 7-6s6.200 2 7 6" /></>

type Look = 'idle' | 'working' | 'done' | 'waiting' | 'stopped'
const LOOK: Record<Look, { ring: string; text: string }> = {
  idle: { ring: 'border-slate-200 bg-ground text-slate-400', text: 'Not started' },
  working: { ring: 'border-slate-200 bg-ground text-accent', text: 'Working' },
  done: { ring: 'border-accent bg-accent text-accent-ink', text: 'Done' },
  waiting: { ring: 'border-st-waiting bg-amber-50 text-amber-700', text: 'Waiting for a person' },
  stopped: { ring: 'border-st-blocked bg-red-50 text-red-700', text: 'Stopped' },
}
const RESULT: Record<AgentStep['result'], Look> = { PASSED: 'done', WAITING: 'waiting', STOPPED: 'stopped' }

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg viewBox="0 0 24 24" className="h-7 w-7" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  )
}

function Station({ look, square = false, children }: { look: Look; square?: boolean; children: ReactNode }) {
  return (
    <span className={`relative z-10 flex h-16 w-16 shrink-0 items-center justify-center border-2 transition-colors duration-500 ${square ? 'rounded-lg' : 'rounded-full'} ${LOOK[look].ring}`}>
      {look === 'working' && <span aria-hidden="true" className="orbit absolute -inset-1 rounded-full border-2 border-transparent border-t-accent border-r-accent" />}
      <Icon>{children}</Icon>
    </span>
  )
}

/** The line to the next station; `gate` marks the point where a person decides. */
function Line({ passed, gate, open }: { passed: boolean; gate?: string; open?: boolean }) {
  return (
    <span aria-hidden="true" className="absolute top-8 left-1/2 hidden h-0.5 w-full bg-slate-200 lg:block">
      <span className={`block h-full bg-accent transition-[width] duration-700 ${passed ? 'w-full' : 'w-0'}`} />
      {gate && (
        <span className="absolute top-1/2 left-1/2 flex -translate-x-1/2 -translate-y-1/2 flex-col items-center">
          <span className={`flex h-6 w-6 items-center justify-center rounded border-2 bg-ground ${passed ? 'border-accent text-accent' : open ? 'border-st-waiting text-amber-700' : 'border-slate-200 text-slate-400'}`}>
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round">{PERSON}</svg>
          </span>
          <span className={`absolute top-7 text-xs whitespace-nowrap ${open ? 'font-semibold text-amber-700' : 'text-slate-500'}`}>{gate}</span>
        </span>
      )}
    </span>
  )
}

export function AgentPipeline({ run, shown, working, chosen, onChoose }: {
  run: AgentRun | null
  shown: number // how many of the run's steps are on screen already
  working: AgentName | null
  chosen: AgentName | null
  onChoose: (a: AgentName) => void
}) {
  const steps = run?.steps.slice(0, shown) ?? []
  const settled = run !== null && working === null && shown >= run.steps.length
  const look = (a: AgentName): Look => {
    if (working === a) return 'working'
    const s = steps.find((x) => x.agent === a)
    if (s?.result === 'WAITING' && working !== null) return 'done' // the person has just decided
    return s ? RESULT[s.result] : 'idle'
  }
  const has = (a: AgentName) => working === a || steps.some((s) => s.agent === a)
  const signing = settled && run.stage === 'WAITING_SIGNATURES'
  const released = signing && run.labels.length > 0 && run.labels.every((l) => l.status === 'RELEASED' || l.status === 'SUPERSEDED')
  const gates: Partial<Record<AgentName, { text: string; open: boolean }>> = {
    writer: { text: settled && run.stage === 'WAITING_WORDING' ? 'RA approves wording' : 'You confirm', open: settled && (run.stage === 'WAITING_CONFIRM' || run.stage === 'WAITING_WORDING') },
    designer: { text: 'You choose', open: settled && run.stage === 'WAITING_LAYOUT' },
  }

  return (
    <ol aria-label="Agents" className="isolate grid grid-cols-2 gap-y-6 sm:grid-cols-3 lg:grid-cols-6">
      {AGENTS.map((a, i) => {
        const state = look(a.id)
        const next = AGENTS[i + 1]
        const gate = gates[a.id]
        return (
          <li key={a.id} className="relative flex flex-col items-center px-2 text-center">
            <Line passed={next ? has(next.id) : signing} gate={gate?.text} open={gate?.open} />
            <button
              type="button"
              disabled={!steps.some((s) => s.agent === a.id)}
              aria-pressed={chosen === a.id}
              onClick={() => onChoose(a.id)}
              className="group flex flex-col items-center rounded-md"
            >
              <Station look={state}>{a.icon}</Station>
              <span className={`mt-3 font-semibold underline-offset-4 group-enabled:group-hover:underline ${state === 'idle' ? 'text-slate-500' : 'text-slate-900'} ${chosen === a.id ? 'underline decoration-accent decoration-2' : ''}`}>
                {a.title}
              </span>
            </button>
            <span className="mt-0.5 max-w-[20ch] text-xs text-slate-500">{state === 'idle' || state === 'done' ? a.job : LOOK[state].text}</span>
          </li>
        )
      })}
      <li className="flex flex-col items-center px-2 text-center">
        <Station square look={released ? 'done' : signing ? 'waiting' : 'idle'}>{PERSON}</Station>
        <span className={`mt-3 font-semibold ${signing ? 'text-slate-900' : 'text-slate-500'}`}>RA and QA</span>
        <span className="mt-0.5 max-w-[20ch] text-xs text-slate-500">{released ? 'Signed and released' : 'Two people sign and release. No agent can.'}</span>
      </li>
    </ol>
  )
}
