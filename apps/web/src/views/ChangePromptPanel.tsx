// FR-69 (ADR-042): describe a product change in plain words. A fixed reading and (optionally) a model
// reading are compared; the person sees the value today and after the change, checks the affected
// labels and confirms. Nothing here changes a fact, commits or drafts.
import { useEffect, useState } from 'react'
import { MicButton } from '../components/MicButton'
import { useSession } from '../components/session-context'
import { fetchChangePrompts, readChange, type ChangePrompt, type FactValue, type ReadingSource } from '../api/changePrompts'

const DECISION_STYLE: Record<ChangePrompt['decision'], string> = {
  PROPOSED: 'border-emerald-300 bg-emerald-50 text-emerald-800',
  NO_CHANGE: 'border-slate-300 bg-slate-50 text-slate-700',
  UNCLEAR: 'border-amber-300 bg-amber-50 text-amber-800',
  NOT_POSSIBLE: 'border-red-300 bg-red-50 text-red-800',
}
const DECISION_TEXT: Record<ChangePrompt['decision'], string> = {
  PROPOSED: 'Compare the old and new values. Nothing has changed yet.',
  NO_CHANGE: 'The product already has this value.',
  UNCLEAR: 'No change is proposed: the sentence leaves something open (see below). Write it more exactly.',
  NOT_POSSIBLE: 'No change is proposed: the sentence names something that does not exist or is not allowed.',
}
const SOURCE_TEXT: Record<ReadingSource, string> = {
  AGREE: 'both readings',
  FIXED_ONLY: 'fixed reading',
  AI_ONLY: 'model only: check',
  DISAGREE: 'readings disagree',
}
const EXAMPLES = [
  'The 15 cm single lumen catheter now has a shelf life of 36 months',
  'All catheters are now sterilised by radiation instead of ethylene oxide',
  'Shelf life of the catheters goes up by 6 months',
]
const LAST = 'lastChangePromptId'

const show = (v: FactValue) => (v === null ? 'not set' : v === true ? 'yes' : v === false ? 'no' : String(v))

export function ChangePromptPanel({ busy, onCheck }: { busy: boolean; onCheck: (p: ChangePrompt) => void }) {
  const { me } = useSession()
  const author = me?.role === 'ENGINEER' || me?.role === 'RA'
  const [text, setText] = useState('')
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [p, setPrompt] = useState<ChangePrompt | null>(null)

  // Coming back from the Wording Assistant: the last sentence is still here.
  useEffect(() => {
    const last = localStorage.getItem(LAST)
    if (!me || !last) return
    let active = true
    fetchChangePrompts()
      .then(({ prompts }) => {
        const found = prompts.find((x) => x.id === last)
        if (!active || !found) return
        setPrompt((now) => now ?? found)
        setText((now) => now || found.text)
      })
      .catch(() => undefined)
    return () => { active = false }
  }, [me])

  const read = () => {
    setReading(true)
    setError(null)
    setPrompt(null)
    readChange(text)
      .then((r) => {
        setPrompt(r)
        localStorage.setItem(LAST, r.id)
      })
      .catch((e: unknown) => setError(String(e)))
      .finally(() => setReading(false))
  }

  return (
    <div className="space-y-3 rounded-md border border-violet-200 bg-white p-4 text-sm">
      <div>
        <div className="text-xs font-semibold tracking-wide text-violet-700">DESCRIBE THE CHANGE (AI-ASSISTED)</div>
        <p className="text-xs text-slate-600">
          Write what changed about the product. You see the old and new value, then the affected labels, and you
          confirm. Synthetic demo data only.
        </p>
      </div>
      <div className="flex flex-wrap items-start gap-2">
        <textarea
          aria-label="Product change"
          value={text}
          maxLength={500}
          rows={2}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. The 15 cm single lumen catheter now has a shelf life of 36 months"
          className="min-w-[24rem] flex-1 rounded border border-slate-300 px-2 py-1"
        />
        <MicButton onText={(said) => setText((t) => `${t} ${said}`.trim().slice(0, 500))} />
        <button
          type="button"
          disabled={reading || busy || !author || !text.trim()}
          onClick={read}
          className="rounded bg-violet-700 px-3 py-1.5 font-medium text-white disabled:opacity-50"
        >
          {reading ? 'Reading…' : 'Read change'}
        </button>
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
        <span className="text-slate-500">Examples:</span>
        {EXAMPLES.map((x) => (
          <button key={x} type="button" onClick={() => setText(x)} className="text-left text-violet-700 underline">{x}</button>
        ))}
      </div>
      {!author && <p className="text-xs text-slate-500">Sign in as an engineer or RA to describe a change.</p>}
      {error && <div className="rounded border border-red-200 bg-red-50 p-2 text-red-800">{error}</div>}
      {p && (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`rounded border px-1.5 py-0.5 font-mono text-xs ${DECISION_STYLE[p.decision]}`}>{p.decision}</span>
            <span className="text-xs text-slate-700">{DECISION_TEXT[p.decision]}</span>
          </div>
          <p className="text-xs text-slate-600">“{p.text}”</p>
          {p.rows.map((r) => (
            <table key={r.fact} className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500">
                  <th className="py-0.5 font-mono">{r.fact}</th><th>Today</th><th>New value</th><th>Read by</th>
                </tr>
              </thead>
              <tbody>
                {(Object.keys(r.before).length > 0 ? Object.entries(r.before) : [['product not clear', null] as const]).map(([sku, before]) => (
                  <tr key={sku} className="border-t border-slate-100">
                    <td className="py-0.5 font-mono">{sku}</td>
                    <td>{p.skus.length > 0 ? show(before) : '—'}</td>
                    <td className="font-semibold">{show(r.after)}</td>
                    <td className={r.source === 'AI_ONLY' || r.source === 'DISAGREE' ? 'font-medium text-amber-700' : 'text-slate-500'}>
                      {SOURCE_TEXT[r.source]}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ))}
          {p.findings.length > 0 && (
            <ul className="space-y-0.5 text-xs">
              {p.findings.map((f, i) => (
                <li key={`${f.code}-${i}`} className={f.severity === 'info' ? 'text-slate-500' : 'text-amber-800'}>
                  <span className="font-mono">{f.code}</span> · {f.detail}
                </li>
              ))}
            </ul>
          )}
          <div className={`text-xs ${p.provider_kind === 'NULL' ? 'text-slate-500' : 'text-violet-700'}`}>
            Model reading: {p.provider_label}{p.model ? ` · ${p.model}` : ''}
            {p.ai?.rationale ? ` · “${p.ai.rationale}”` : ''}
          </div>
          {p.ai?.findings.map((f, i) => (
            <div key={`ai-${f.code}-${i}`} className={`text-xs ${f.severity === 'reject' ? 'text-red-800' : 'text-slate-500'}`}>
              Model answer: <span className="font-mono">{f.code}</span> · {f.detail}
            </div>
          ))}
          {p.ignored.length > 0 && (
            <div className="text-xs text-slate-600">Not used (as listed by the model): {p.ignored.map((x) => `“${x}”`).join(', ')}</div>
          )}
          {p.change && (
            <button
              type="button"
              disabled={busy || reading || !author}
              onClick={() => onCheck(p)}
              className="rounded bg-slate-900 px-3 py-1.5 font-medium text-white disabled:opacity-50"
            >
              These values are right: show the affected labels
            </button>
          )}
        </div>
      )}
    </div>
  )
}
