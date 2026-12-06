// FR-73 Review & Evidence: separate RA and QA decisions on the same artifact hash, the release gate,
// state history from the ledger, "Why am I here?" trace, evidence pack download and chain check.
// Signatures are Part 11-style demonstration controls, never "Part 11 compliant".
import { useCallback, useEffect, useState } from 'react'
import {
  decide,
  evidenceUrl,
  fetchApprovals,
  fetchAudit,
  fetchGate,
  fetchTrace,
  releaseLabel,
  verifyChain,
  type ChainCheck,
  type Gate,
  type LedgerEntry,
  type Signature,
  type Trace,
} from '../api/governance'
import { artworkUrl, fetchLabel, fetchLabels, hashParam, type LabelDetail, type LabelSummary } from '../api/labels'
import { RevisionOptions } from '../components/RevisionOptions'
import { useSession } from '../components/session-context'

const short = (h: string | null | undefined) => (h ? `${h.slice(0, 15)}…${h.slice(-6)}` : '—')

function GatePanel({ gate }: { gate: Gate }) {
  if (gate.state === 'RELEASED' || gate.state === 'SUPERSEDED') {
    return (
      <div className="rounded-md border border-slate-300 bg-slate-50 p-3 text-sm">
        <div className="font-semibold">{gate.state === 'RELEASED' ? 'Released' : 'Superseded by a newer release'}</div>
        <p className="mt-1 text-xs text-slate-500">{gate.wording}</p>
      </div>
    )
  }
  return (
    <div className={`rounded-md border p-3 text-sm ${gate.allowed ? 'border-emerald-300 bg-emerald-50' : 'border-red-200 bg-red-50'}`}>
      <div className="font-semibold">{gate.allowed ? 'Release gate: all conditions met' : `Release gate: blocked (${gate.reasons.length})`}</div>
      <ul className="mt-1 list-disc pl-5 text-xs">
        {gate.reasons.map((r) => (
          <li key={r.code}>
            <span className="font-mono">{r.code}</span>: {r.message}
          </li>
        ))}
      </ul>
      {gate.release_set && gate.release_set.length > 0 && (
        <div className="mt-2 text-xs">
          <div className="font-semibold">Released together with (pack levels of this SKU must agree)</div>
          <ul className="list-disc pl-5">
            {gate.release_set.map((m) => (
              <li key={m.variant_id}>
                <span className="font-mono">{m.variant_id}</span> ({m.state}):{' '}
                {m.ready ? 'ready' : m.revision_id ? 'not ready: verify and sign it before releasing' : 'not drafted yet: draft it for this change'}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="mt-1 text-xs text-slate-500">{gate.wording}</p>
    </div>
  )
}

function SignForm({ detail, onDone }: { detail: LabelDetail; onDone: (message: string) => void }) {
  const { me } = useSession()
  const [decision, setDecision] = useState('APPROVE')
  const [reason, setReason] = useState('')
  const [password, setPassword] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  if (!me || (me.role !== 'RA' && me.role !== 'QA')) {
    return <p className="text-xs text-slate-500">Sign in as an RA or QA user to record a decision.</p>
  }
  const stage = me.role === 'RA' ? 'PENDING_RA' : 'PENDING_QA'
  if (detail.status !== stage) {
    return <p className="text-xs text-slate-500">{me.role} signs at {stage}; this revision is {detail.status}.</p>
  }
  return (
    <form
      className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3 text-sm"
      onSubmit={(e) => {
        e.preventDefault()
        setMsg(null)
        decide(detail.revision_id, { decision, reason, password, artifact_hash: detail.artifact_hash ?? '' })
          .then((r) => {
            setPassword('')
            setReason('')
            // the parent shows the confirmation: this form remounts when the state changes
            onDone(`Signature recorded: ${r.signature.role} ${r.signature.decision} → ${r.status} (artifact ${short(r.signature.artifact_hash)})`)
          })
          .catch((err: unknown) => setMsg(String(err)))
      }}
    >
      <div className="text-xs text-slate-600">
        You are signing artifact <span className="font-mono">{short(detail.artifact_hash)}</span> as <b>{me.role}</b> (re-enter your password).
      </div>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Decision" value={decision} onChange={(e) => setDecision(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
          {['APPROVE', 'NEEDS_CORRECTION', 'REJECT', 'ABSTAIN'].map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <input aria-label="Reason" required minLength={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="reason (required)" className="min-w-0 flex-1 rounded border border-slate-300 px-2 py-1" />
        <input aria-label="Re-enter password" required type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="password" className="w-32 rounded border border-slate-300 px-2 py-1" />
        <button type="submit" className="rounded bg-slate-900 px-3 py-1 font-medium text-white">Sign</button>
      </div>
      {msg && <div className="text-xs">{msg.replace('Error: ', '')}</div>}
    </form>
  )
}

function TracePanel({ trace }: { trace: Trace }) {
  const hop = 'rounded border border-slate-200 bg-white p-2'
  return (
    <div className="space-y-1 text-xs">
      <div className={hop}>
        <b>Element</b> <span className="font-mono">{trace.element.key}</span> · “{trace.element.printed_text}”
        {trace.element.phrase && <> · phrase {trace.element.phrase.key} ({trace.element.phrase.status})</>}
      </div>
      {trace.obligation ? (
        <div className={hop}>
          <b>Obligation</b> {trace.obligation.element_type} · {trace.obligation.severity} · required {JSON.stringify(trace.obligation.required_value)}
        </div>
      ) : (
        <div className={hop}>
          <b>Not an obligation</b>: approved exception <span className="font-mono">{trace.non_obligation_exception}</span>
        </div>
      )}
      {trace.rules.map((r) => (
        <div key={r.rule} className={hop}>
          <b>Rule</b> <span className="font-mono">{r.rule}</span> · {r.citation}
          {r.source && (
            <div className="text-slate-600">
              Source {r.source.document_id} · {r.source.exact_clause} · {r.source.verified ? `verified by ${r.source.verified_by ?? '?'}` : 'NOT verified'}
              {r.review && <> · review: {r.review.reviewer_kind}</>}
            </div>
          )}
        </div>
      ))}
      {trace.facts.length > 0 && (
        <div className={hop}>
          <b>Facts</b> {trace.facts.map((f) => `${f.key} = ${JSON.stringify(f.value)}`).join(' · ')}
        </div>
      )}
      <div className={hop}>
        <b>Approvals</b>{' '}
        {trace.approvals.length === 0
          ? 'none yet'
          : trace.approvals.map((a) => `${a.role} ${a.decision} by ${a.actor_id} on ${short(a.artifact_hash)}`).join(' · ')}
      </div>
      <div className={hop}>
        <b>ECO</b> {trace.eco ? `${trace.eco.eco_id} (${trace.eco.status})` : 'none (no change request)'}
      </div>
      {trace.missing_links.length > 0 && (
        <div className="rounded border border-amber-300 bg-amber-50 p-2">
          <b>Missing links:</b> {trace.missing_links.join('; ')}
        </div>
      )}
    </div>
  )
}

export function ReviewEvidence() {
  const { me } = useSession()
  const [labels, setLabels] = useState<LabelSummary[]>([])
  const [rev, setRev] = useState(() => hashParam('rev') ?? '')
  const [detail, setDetail] = useState<LabelDetail | null>(null)
  const [gate, setGate] = useState<Gate | null>(null)
  const [sigs, setSigs] = useState<Signature[]>([])
  const [events, setEvents] = useState<LedgerEntry[] | null>(null)
  const [chain, setChain] = useState<ChainCheck | null>(null)
  const [trace, setTrace] = useState<Trace | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    fetchLabels()
      .then((l) => {
        const real = l.filter((x) => !x.sandbox)
        setLabels(real)
        if (!hashParam('rev') && real[0]) setRev(real[0].revision_id)
      })
      .catch((e: unknown) => setMsg(String(e)))
  }, [])

  const load = useCallback(() => {
    if (!rev) return
    fetchLabels()
      .then((l) => setLabels(l.filter((x) => !x.sandbox)))
      .catch(() => undefined)
    fetchLabel(rev).then(setDetail).catch((e: unknown) => setMsg(String(e)))
    fetchGate(rev).then(setGate).catch(() => setGate(null))
    fetchApprovals(rev).then(setSigs).catch(() => setSigs([]))
    if (me) fetchAudit(rev).then((a) => setEvents(a.events)).catch(() => setEvents(null))
  }, [rev, me])
  useEffect(load, [load])

  const canRelease = me && (me.role === 'ENGINEER' || me.role === 'QA')
  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Review &amp; Evidence</h2>
        <p className="text-sm text-slate-600">
          RA and QA sign the same artifact hash; any later change to the file, rules, facts or phrases voids the signatures. Signatures here are Part 11-style demonstration controls on simulated accounts, not validated e-signatures.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-2 rounded-md border border-slate-200 bg-white p-4 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Revision</span>
          <select
            value={rev}
            onChange={(e) => {
              setTrace(null)
              setRev(e.target.value)
            }}
            className="rounded border border-slate-300 px-2 py-1 font-mono"
          >
            <RevisionOptions labels={labels} selected={rev} />
          </select>
        </label>
        {detail && <span className="rounded bg-slate-900 px-2 py-1 text-xs font-semibold text-white">{detail.status}</span>}
        {me && rev && (
          <a href={evidenceUrl(rev)} className="rounded border border-slate-400 px-2 py-1 text-xs font-medium hover:bg-slate-100">Download evidence pack</a>
        )}
        {canRelease && detail?.status === 'APPROVED' && (
          <button
            type="button"
            onClick={() => {
              setMsg(null)
              releaseLabel(rev)
                .then((r) =>
                  setMsg(
                    `Released${r.released_with?.length ? ` together with ${r.released_with.join(', ')}` : ''}` +
                      `${r.change_released ? '; every affected variant is now released (ECO closed)' : ''}.`,
                  ),
                )
                .catch((e: unknown) => setMsg(String(e)))
                .finally(load)
            }}
            className="rounded bg-emerald-700 px-3 py-1.5 font-medium text-white"
          >
            Release (gate-checked)
          </button>
        )}
      </div>
      {msg && <div className="rounded-md border border-slate-300 bg-white p-3 text-sm">{msg.replace('Error: ', '')}</div>}
      {detail && (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="space-y-3">
            {detail.artifact_hash && <img src={artworkUrl(rev)} alt={`Artwork ${rev}`} className="w-full rounded border border-slate-200 bg-white" />}
            <div className="text-xs text-slate-600">
              artifact <span className="font-mono">{short(detail.artifact_hash)}</span> · rules <span className="font-mono">{short(detail.ruleset_hash)}</span> · facts <span className="font-mono">{short(detail.facts_hash)}</span>
            </div>
            <div>
              <div className="mb-1 text-xs font-semibold tracking-wide text-slate-500">WHY AM I HERE? (click an element)</div>
              <div className="flex flex-wrap gap-1">
                {detail.elements.map((el) => (
                  <button key={el.key} type="button" onClick={() => fetchTrace(rev, el.key).then(setTrace).catch((e: unknown) => setMsg(String(e)))} className="rounded border border-slate-300 bg-white px-1.5 py-0.5 font-mono text-xs hover:border-slate-600">
                    {el.key}
                  </button>
                ))}
              </div>
              {trace && <div className="mt-2"><TracePanel trace={trace} /></div>}
            </div>
          </div>
          <div className="space-y-3">
            {gate && <GatePanel gate={gate} />}
            {/* keyed by signer + revision + state: one signer's reason can never carry over to the next */}
            <SignForm key={`${me?.user_id ?? ''}:${detail.revision_id}:${detail.status}`} detail={detail} onDone={(m) => {
              setMsg(m)
              load()
            }} />
            <div className="rounded-md border border-slate-200 bg-white p-3 text-xs">
              <div className="mb-1 font-semibold tracking-wide text-slate-500">SIGNATURES</div>
              {sigs.length === 0 && <p className="text-slate-500">None yet.</p>}
              {sigs.map((s) => (
                <div key={s.approval_id} className="border-t border-slate-100 py-1 first:border-0">
                  <b>{s.role}</b> {s.decision} · {s.display_name ?? s.actor_id} · {s.signed_at_utc} · artifact <span className="font-mono">{short(s.artifact_hash)}</span>
                  <div className="text-slate-500">“{s.reason}” · {s.meaning}</div>
                </div>
              ))}
            </div>
            <div className="rounded-md border border-slate-200 bg-white p-3 text-xs">
              <div className="mb-1 flex items-center justify-between font-semibold tracking-wide text-slate-500">
                <span>STATE HISTORY (AUDIT LEDGER)</span>
                {me && (
                  <button type="button" onClick={() => verifyChain().then(setChain).catch((e: unknown) => setMsg(String(e)))} className="rounded border border-slate-300 px-1.5 py-0.5 font-normal normal-case tracking-normal hover:bg-slate-100">
                    Verify chain
                  </button>
                )}
              </div>
              {chain && (
                <p className={chain.ok ? 'text-emerald-800' : 'text-red-700'}>
                  {chain.ok ? `Chain intact (${chain.events_checked} events).` : `Chain broken at #${chain.first_bad_seq}: ${chain.problem}`} {chain.limitation}.
                </p>
              )}
              {!me && <p className="text-slate-500">Sign in to see the audit trail.</p>}
              {me && events && events.length > 0 && (
                <p className="mb-1 text-slate-500">Step · event · actor · time. “#n” is the global ledger number: other records’ events fill the gaps.</p>
              )}
              {me && events?.map((ev, i) => (
                <div key={ev.seq} className="font-mono">
                  {i + 1}. <span className="text-slate-400">#{ev.seq}</span> {ev.event_type} {String(ev.payload.from ?? '')}{ev.payload.to ? ` → ${String(ev.payload.to)}` : ''} · {ev.actor_id ?? '—'} · {ev.created_at.slice(0, 19)}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
