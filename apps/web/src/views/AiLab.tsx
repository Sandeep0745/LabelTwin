// AODCL (P1, FR-61…FR-63): RESEARCH DEMO ONLY. Shows the quoted source sentence, every gate, the
// counterexample lab and the RA review. AI requests are OFF: responses are hand-written FIXTURES,
// labelled as such, never presented as model output. Nothing here can activate a rule.
import { useEffect, useState } from 'react'
import { fetchAiStatus, fetchAiTasks, reviewAi, runAiTask, type AiCandidateView, type AiTask } from '../api/ai'
import { useSession } from '../components/session-context'

const DECISION: Record<string, string> = {
  NEEDS_REVIEW: 'bg-amber-500 text-white',
  REJECTED: 'bg-red-600 text-white',
  ABSTAINED: 'bg-slate-500 text-white',
  STALE: 'bg-slate-700 text-white',
}

export function AiLab() {
  const { me } = useSession()
  const [tasks, setTasks] = useState<AiTask[]>([])
  const [task, setTask] = useState('AI-DEMO-1')
  const [mode, setMode] = useState('')
  const [out, setOut] = useState<AiCandidateView | null>(null)
  const [note, setNote] = useState('')
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    fetchAiTasks().then(setTasks).catch((e: unknown) => setMsg(String(e)))
    fetchAiStatus().then((s) => setMode(s.mode)).catch(() => undefined)
  }, [])

  const run = () => {
    setMsg(null)
    setOut(null)
    runAiTask(task).then(setOut).catch((e: unknown) => setMsg(String(e)))
  }
  const review = (decision: string) => {
    if (!out) return
    setMsg(null)
    reviewAi(out.candidate_row_id, decision, note).then(setOut).catch((e: unknown) => setMsg(String(e)))
  }

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">
          AI Obligation Lab <span className="ml-2 rounded bg-amber-200 px-2 py-0.5 text-xs font-semibold text-amber-900">RESEARCH DEMO ONLY</span>
        </h2>
        <p className="text-sm text-slate-600">
          Proposes a candidate obligation from a curated, hashed source excerpt, then tries to break it: exact-quote evidence gate, typed DSL, and a counterexample lab. A pass means “a qualified reviewer may look at it”, never “legally correct”. Mode: <b>{mode || '…'}</b>.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-2 rounded-md border border-slate-200 bg-white p-4 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Task</span>
          <select value={task} onChange={(e) => setTask(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
            {tasks.map((t) => (
              <option key={t.task_id} value={t.task_id}>
                [{t.kind}] {t.title}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={run} className="rounded bg-slate-900 px-3 py-1.5 font-medium text-white">
          Propose and challenge
        </button>
        {!me && <span className="text-xs text-slate-500">Sign in as engineer or ra.</span>}
      </div>
      {msg && <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{msg.replace('Error: ', '')}</div>}
      {out && (
        <div className="space-y-3">
          <div className={`rounded-md border p-2 text-sm font-semibold ${out.provider.kind === 'LIVE' || out.provider.kind === 'RECORDED' ? 'border-sky-300 bg-sky-50' : 'border-amber-300 bg-amber-50 text-amber-900'}`}>
            Source of this proposal: {out.provider_label}
          </div>
          <div className="flex items-center gap-3">
            <span className={`rounded px-3 py-1 text-sm font-semibold ${DECISION[out.decision] ?? 'bg-slate-200'}`}>{out.decision.replaceAll('_', ' ')}</span>
            <span className="text-sm text-slate-600">decided at: {out.stage}</span>
          </div>
          <ul className="list-disc pl-5 text-sm">
            {out.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
          {out.candidate?.retrieved_spans.map((s) => (
            <blockquote key={`${s.document_id}:${s.start}`} className="rounded border-l-4 border-slate-400 bg-white p-2 text-sm">
              “{s.quoted_text}”
              <div className="text-xs text-slate-500">{s.document_id} [{s.start}:{s.end}]</div>
            </blockquote>
          ))}
          {out.candidate && (
            <div className="rounded-md border border-slate-200 bg-white p-3 text-xs">
              <b>{out.candidate.action}</b> <span className="font-mono">{out.candidate.element_key}</span> when{' '}
              <span className="font-mono">{JSON.stringify(out.candidate.applicability_dsl)}</span>
              <div className="mt-1 text-slate-600">{out.candidate.rationale}</div>
              {out.candidate.uncertainties.length > 0 && <div className="text-amber-800">Uncertain: {out.candidate.uncertainties.join('; ')}</div>}
            </div>
          )}
          <div className="flex flex-wrap gap-1 text-xs">
            {out.gates.map((g) => (
              <span key={g.name} title={g.detail} className={`rounded px-2 py-0.5 ${g.passed ? 'bg-emerald-100 text-emerald-900' : 'bg-red-100 text-red-800'}`}>
                {g.passed ? '✓' : '✗'} {g.name}
              </span>
            ))}
          </div>
          {out.lab.length > 0 && (
            <table className="w-full rounded border border-slate-200 bg-white text-left text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr><th className="p-1.5">Counterexample lab</th><th className="p-1.5">Context</th><th className="p-1.5">Facts</th><th className="p-1.5">Expected</th><th className="p-1.5">Actual</th></tr>
              </thead>
              <tbody>
                {out.lab.map((c) => (
                  <tr key={c.name} className={`border-t border-slate-100 ${c.passed ? '' : 'bg-red-50'}`}>
                    <td className="p-1.5">{c.name}</td>
                    <td className="p-1.5 font-mono">{JSON.stringify(c.context)}</td>
                    <td className="p-1.5 font-mono">{JSON.stringify(c.facts)}</td>
                    <td className="p-1.5">{c.expected}</td>
                    <td className="p-1.5 font-semibold">{c.actual}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {Object.keys(out.diff).length > 0 && (
            <div className="text-xs text-slate-700">
              Against today’s approved rules: <b>{out.diff.candidate_only_new?.length ?? 0}</b> variants would gain a new obligation, {out.diff.shared?.length ?? 0} already have it, {out.diff.uncertain?.length ?? 0} uncertain, {out.diff.not_applicable?.length ?? 0} not applicable.
            </div>
          )}
          <details className="text-xs">
            <summary className="cursor-pointer text-slate-600">Raw output (stored for audit)</summary>
            <pre className="mt-1 overflow-x-auto rounded bg-slate-900 p-2 text-slate-100">{out.raw_output}</pre>
          </details>
          {me?.role === 'RA' && out.review.decision === null && (
            <div className="flex flex-wrap items-center gap-2 rounded-md border border-slate-200 bg-slate-50 p-3 text-sm">
              <input aria-label="Review note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="review note (required)" className="min-w-0 flex-1 rounded border border-slate-300 px-2 py-1" />
              {['ACCEPT_FOR_DEMO', 'EDIT', 'REJECT', 'DEFER'].map((d) => (
                <button key={d} type="button" onClick={() => review(d)} className="rounded border border-slate-400 px-2 py-1 text-xs font-medium hover:bg-white">
                  {d.replaceAll('_', ' ')}
                </button>
              ))}
            </div>
          )}
          {out.review.decision && (
            <div className="rounded-md border border-slate-300 bg-white p-3 text-xs">
              Reviewed: <b>{out.review.decision}</b> by {out.review.reviewer_id} · “{out.review.note}”. Nothing was activated.
              {out.draft_rule_yaml && <pre className="mt-2 overflow-x-auto rounded bg-slate-100 p-2">{out.draft_rule_yaml}</pre>}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
