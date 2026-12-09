// Wording assistant (FR-64, ADR-034; case study approach #1 "GenAI authoring assistant").
// AI drafts one library phrase in one language, grounded on the saved clause its rules cite.
// Fixed checks run first. A person adopts a passing text as a DRAFT (labels using it are blocked);
// an RA who did not adopt it approves the exact text. AI never approves or releases anything.
import { useEffect, useState } from 'react'
import {
  adoptDraft,
  approveDraft,
  dismissDraft,
  fetchPhraseDrafts,
  requestDraft,
  withdrawDraft,
  type DraftRound,
  type PhraseDraft,
  type PhraseDraftList,
} from '../api/phraseDrafts'
import { hashParam } from '../api/labels'
import { useSession } from '../components/session-context'

const STATUS_STYLE: Record<string, string> = {
  APPROVED_FOR_DEMO: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  DRAFT_PENDING_REVIEW: 'bg-amber-100 text-amber-900 border-amber-300',
  NEEDS_REVIEW: 'bg-sky-100 text-sky-800 border-sky-300',
  REJECTED: 'bg-red-100 text-red-800 border-red-300',
  ABSTAINED: 'bg-slate-100 text-slate-700 border-slate-300',
}

function Chip({ text }: { text: string }) {
  return (
    <span className={`rounded border px-1.5 py-0.5 font-mono text-xs ${STATUS_STYLE[text] ?? 'border-slate-300 bg-white text-slate-700'}`}>
      {text}
    </span>
  )
}

function Rounds({ d }: { d: PhraseDraft }) {
  const answered = d.rounds.filter((r) => r.provider_kind !== 'NULL')
  if (answered.length === 0) return null
  const backText = (r: DraftRound) =>
    r.back === null ? null
    : r.back.text === null ? 'Not read back into English: no model answered.'
    : `Read back into English (the reader did not see the English): “${r.back.text}” · ${r.back.verdict === 'NO_DIFFERENCE_FOUND' ? 'no difference found by the fixed checks' : 'the meaning may differ'}`
  return (
    <details className="rounded border border-violet-200 bg-violet-50/40 p-2 text-xs" open={answered.length > 1}>
      <summary className="cursor-pointer font-medium text-slate-900">
        {answered.length === 1 ? '1 try' : `${answered.length} tries; try ${d.shown_round} is shown above`} (at most {d.max_rounds}): if the checks find a problem, the AI gets the reasons and tries again
      </summary>
      <ol className="mt-1 space-y-1">
        {answered.map((r) => (
          <li key={r.no}>
            <b>Try {r.no}:</b> {r.text ?? 'no text'}
            {backText(r) && <div className={r.back?.verdict === 'REVIEW' ? 'text-amber-800' : 'text-slate-600'}>{backText(r)}</div>}
            {r.problems.map((p, i) => (
              <div key={`${p.code}-${i}`} className="text-red-800">{p.detail} <span className="font-mono">({p.code})</span></div>
            ))}
          </li>
        ))}
      </ol>
    </details>
  )
}

function DraftCard({ d, onDone }: { d: PhraseDraft; onDone: (d: PhraseDraft) => void }) {
  const { me } = useSession()
  const [text, setText] = useState(d.proposed_text ?? '')
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const author = me?.role === 'ENGINEER' || me?.role === 'RA'
  const ra = me?.role === 'RA'

  async function act(fn: () => Promise<PhraseDraft>) {
    setBusy(true)
    setError('')
    try {
      onDone(await fn())
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-2 rounded border border-slate-200 bg-white p-4 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono font-semibold">{d.phrase_key}</span>
        <span className="font-mono">{d.language}</span>
        <Chip text={d.decision} />
        <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-white">{d.status}</span>
        <span className={`text-xs ${d.provider_kind === 'LIVE' || d.provider_kind === 'RECORDED' ? 'text-violet-700' : 'text-amber-700'}`}>
          {d.provider_label}{d.model ? ` · ${d.model}` : ''}
        </span>
        <span className="ml-auto font-mono text-xs text-slate-400">{d.id} · {d.created_by}</span>
      </div>
      <div className="grid gap-2 md:grid-cols-2">
        <div>
          <p className="text-xs text-slate-500">
            {d.status === 'PROPOSED' ? 'Today' : 'Before this draft'} ({d.current ? d.current.status : 'no text in this language'})
          </p>
          <p className="rounded bg-slate-50 p-2">{d.current?.text ?? '—'}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500">{d.adopted_text ? `Adopted${d.edited ? ' (edited by a person)' : ''}` : 'AI proposal'}</p>
          <p className="rounded bg-sky-50 p-2">{d.adopted_text ?? d.proposed_text ?? '—'}</p>
        </div>
      </div>
      {d.rationale && (
        <p className="text-xs text-slate-600">
          Rationale ({d.provider_kind === 'FIXTURE' ? 'hand-written fixture' : 'AI'}): {d.rationale}
        </p>
      )}
      {d.source_quote && <p className="text-xs text-slate-600">Quoted source: “{d.source_quote}”</p>}
      <p className="text-xs text-slate-500">
        Grounded on: {d.grounding.length ? d.grounding.map((g) => g.ref).join(' · ') : 'no saved excerpt'} · prompt {d.prompt_version}
      </p>
      {d.findings.length > 0 && (
        <ul className="list-disc pl-5 text-xs">
          {d.findings.map((f, i) => (
            <li key={i} className={f.severity === 'reject' ? 'text-red-700' : 'text-slate-600'}>
              <span className="font-mono">{f.code}</span>: {f.detail}
            </li>
          ))}
        </ul>
      )}
      <Rounds d={d} />
      {d.translation_check && (
        <details className="text-xs">
          <summary className="cursor-pointer text-slate-600">
            Translation consistency (advisory): {d.translation_check.verdict} · {d.translation_check.findings.length} finding(s)
          </summary>
          <ul className="list-disc pl-5">
            {d.translation_check.findings.map((f, i) => (
              <li key={i}><span className="font-mono">{f.check_id}</span> ({f.severity}): {f.message}</li>
            ))}
          </ul>
        </details>
      )}
      {d.close_reason && <p className="text-xs text-slate-500">Closed by {d.closed_by}: {d.close_reason}</p>}
      {d.adopted_by && <p className="text-xs text-slate-500">Adopted by {d.adopted_by}{d.approved_by ? ` · approved by ${d.approved_by}` : ''}</p>}

      {d.status === 'PROPOSED' && author && (
        <div className="space-y-2 border-t pt-2">
          {d.decision === 'NEEDS_REVIEW' && (
            <>
              <label className="grid gap-1 text-xs">
                Text to adopt (edit if needed; your edit passes the same checks)
                <textarea className="rounded border p-2 text-sm" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
              </label>
              <button className="rounded bg-sky-700 px-3 py-1 text-white disabled:opacity-50" disabled={busy || !text.trim()}
                onClick={() => void act(() => adoptDraft(d.id, text === d.proposed_text ? undefined : text))}>
                Adopt as DRAFT (blocks labels until an RA approves)
              </button>
            </>
          )}
          <div className="flex gap-2">
            <input className="flex-1 rounded border px-2 py-1 text-xs" placeholder="Reason to dismiss" value={reason} onChange={(e) => setReason(e.target.value)} />
            <button className="rounded border px-3 py-1 text-xs disabled:opacity-50" disabled={busy || !reason.trim()}
              onClick={() => void act(() => dismissDraft(d.id, reason))}>Dismiss</button>
          </div>
        </div>
      )}
      {(d.status === 'ADOPTED' || d.status === 'APPROVED') && ra && (
        <div className="flex flex-wrap gap-2 border-t pt-2">
          <input className="flex-1 rounded border px-2 py-1 text-xs" placeholder="Reason (recorded in the ledger)" value={reason} onChange={(e) => setReason(e.target.value)} />
          {d.status === 'ADOPTED' && (
            <button className="rounded bg-emerald-700 px-3 py-1 text-xs text-white disabled:opacity-50"
              disabled={busy || !reason.trim() || d.adopted_by === me?.display_name}
              title={d.adopted_by === me?.display_name ? 'You adopted it: another RA approves' : ''}
              onClick={() => void act(() => approveDraft(d.id, reason, d.adopted_text_sha256 ?? ''))}>
              Approve this exact text
            </button>
          )}
          <button className="rounded border border-red-300 px-3 py-1 text-xs text-red-800 disabled:opacity-50" disabled={busy || !reason.trim()}
            onClick={() => void act(() => withdrawDraft(d.id, reason))}>Withdraw (file text applies again)</button>
        </div>
      )}
      {error && <p className="rounded border border-red-300 bg-red-50 p-2 text-xs text-red-800">{error}</p>}
    </div>
  )
}

export function WordingAssistant() {
  const { me } = useSession()
  const [data, setData] = useState<PhraseDraftList>()
  // The Impact Workspace links here with the missing phrase and language.
  const [key, setKey] = useState(() => hashParam('phrase') ?? '')
  const [lang, setLang] = useState(() => hashParam('lang') ?? 'de')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [filter, setFilter] = useState<'open' | 'all'>('open')  // open = proposed or in effect

  async function reload() {
    try {
      setData(await fetchPhraseDrafts())
    } catch (e) {
      setError(String(e))
    }
  }

  useEffect(() => {
    if (!me) return
    fetchPhraseDrafts().then(setData).catch((e: unknown) => setError(String(e)))
  }, [me])

  async function ask() {
    setBusy(true)
    setError('')
    try {
      await requestDraft(key, lang, note)
      setNote('')
      await reload()
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const author = me?.role === 'ENGINEER' || me?.role === 'RA'
  const languages = data ? ['en', ...data.languages.filter((l) => l !== 'en')] : []
  const drafts = data?.drafts.filter((d) => filter === 'all' || ['PROPOSED', 'ADOPTED', 'APPROVED'].includes(d.status)) ?? []

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Wording Assistant</h2>
        <p className="text-sm text-slate-500">
          AI-assisted, human-approved. AI drafts a phrase wording or translation from the
          saved clause its rules cite, the reviewed English text and the glossary. Fixed checks reject claims, invented
          quotes and untranslated text. An adopted text is a DRAFT that blocks every label using it until a different RA
          approves it.
        </p>
      </div>
      {!me && <p className="text-sm text-amber-700">Sign in to use the assistant.</p>}
      {error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {data && (
        <>
          <p className="rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">{data.notice}</p>
          <p className="text-xs text-slate-500">
            AI mode: <b>{data.ai.mode}</b> · live calls today {data.ai.live_calls_today}
            {data.ai.daily_cap ? ` of ${data.ai.daily_cap}` : ''} · prompt {data.ai.prompt_version}
          </p>

          <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
            <h3 className="font-semibold text-slate-900">Phrase library in effect (file + adopted wording)</h3>
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500">
                <tr><th className="py-1">Phrase</th>{languages.map((l) => <th key={l}>{l}</th>)}</tr>
              </thead>
              <tbody>
                {data.phrases.map((p) => (
                  <tr key={p.key} className="border-t align-top">
                    <td className="py-1.5 pr-3">
                      <p className="font-mono">{p.key}</p>
                      <p className="text-slate-500">{p.purpose}</p>
                    </td>
                    {languages.map((l) => {
                      const t = p.translations[l]
                      return (
                        <td key={l} className="pr-3">
                          {t ? (
                            <>
                              <p>{t.text}</p>
                              <Chip text={t.status} />
                              {t.draft_id && <span className="ml-1 font-mono text-slate-500">{t.draft_id}</span>}
                            </>
                          ) : (
                            <span className="text-slate-400">no text</span>
                          )}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {author && (
            <div className="flex flex-wrap items-end gap-3 rounded border border-slate-200 bg-white p-4 text-sm">
              <label className="grid gap-1 text-xs">
                Phrase
                <select className="rounded border px-2 py-1" value={key} onChange={(e) => setKey(e.target.value)}>
                  <option value="">Choose…</option>
                  {data.phrases.map((p) => <option key={p.key}>{p.key}</option>)}
                </select>
              </label>
              <label className="grid gap-1 text-xs">
                Language
                <select className="rounded border px-2 py-1" value={lang} onChange={(e) => setLang(e.target.value)}>
                  {languages.map((l) => <option key={l}>{l}</option>)}
                </select>
              </label>
              <label className="grid flex-1 gap-1 text-xs">
                Note for the model (optional, treated as data)
                <input className="rounded border px-2 py-1" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
              </label>
              <button
                type="button"
                className="py-1.5 text-xs text-violet-700 underline"
                onClick={() => {
                  // The exact input of a committed Gemini run, so its saved answer can be replayed offline.
                  setKey('MR_CONDITIONAL_STATEMENT')
                  setLang('de')
                  setNote('German label planned for the MR Conditional catheter')
                }}
              >
                Example with a saved Gemini answer
              </button>
              <button className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50" disabled={busy || !key} onClick={() => void ask()}>
                {busy ? 'Drafting…' : 'Draft wording'}
              </button>
            </div>
          )}

          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <h3 className="font-semibold text-slate-900">Drafts</h3>
              <select className="rounded border px-2 py-1 text-xs" value={filter} onChange={(e) => setFilter(e.target.value as 'open' | 'all')}>
                <option value="open">Open or in effect (proposed, adopted, approved)</option>
                <option value="all">All</option>
              </select>
            </div>
            {drafts.length === 0 && <p className="text-xs text-slate-500">No drafts.</p>}
            {drafts.map((d) => <DraftCard key={d.id} d={d} onDone={() => void reload()} />)}
          </div>
        </>
      )}
    </section>
  )
}
