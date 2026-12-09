// FR-73 Review & Evidence: separate RA and QA decisions on the same artifact hash, the release gate,
// state history from the ledger, "Why am I here?" trace, evidence pack download and chain check.
// Signatures are Part 11-style demonstration controls, never "Part 11 compliant".
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  evidenceUrl, printReadyUrl, fetchApprovals, fetchAudit, fetchGate, releaseLabel, verifyChain,
  type ChainCheck, type Gate, type LedgerEntry, type Signature,
} from '../api/governance'
import { fetchLabel, fetchLabels, hashParam, type LabelDetail, type LabelSummary } from '../api/labels'
import { ElementTrace } from '../components/ElementTrace'
import { RevisionOptions } from '../components/RevisionOptions'
import { conditions, eventText, refused, statusText, steps, stepsDone, when, type Step } from '../components/review-text'
import { useSession } from '../components/session-context'
import { SignatureCard } from '../components/SignatureCard'

const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
const TICK = 'm4 8.5 2.8 2.8L12 5.5'
const CROSS = 'M5 5l6 6M11 5l-6 6'
const OPEN = new Set(['PENDING_RA', 'PENDING_QA', 'APPROVED'])
const STOPPED = new Set(['NEEDS_CORRECTION', 'REJECTED', 'ABSTAINED'])

function Mark({ d, color, size = 'h-5 w-5' }: { d: string; color: string; size?: string }) {
  return (
    <span className={`flex shrink-0 items-center justify-center rounded-full text-rail ${size}`} style={{ background: color }}>
      <svg viewBox="0 0 16 16" className="h-3/4 w-3/4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
    </span>
  )
}

function Progress({ list, status }: { list: Step[]; status: string }) {
  const done = stepsDone(status)
  const stopped = STOPPED.has(status)
  return (
    <ol className="grid grid-cols-1 gap-y-2 sm:grid-cols-5" aria-label="Way to release">
      {list.map((s, i) => {
        const ok = i < done
        const now = i === done
        return (
          <li key={s.todo} aria-current={now ? 'step' : undefined} className="relative flex gap-3 sm:block">
            {i > 0 && <span aria-hidden="true" className={`absolute top-3.5 right-1/2 left-[-50%] h-0.5 max-sm:hidden ${ok || now ? 'bg-st-released' : 'bg-slate-200'}`} />}
            <span className="relative z-10 flex sm:justify-center">
              {ok ? <span className="cell-hit" style={{ animationDelay: `${i * 90}ms` }}><Mark d={TICK} color="var(--color-st-released)" size="h-7 w-7" /></span>
                : now && stopped ? <Mark d={CROSS} color="var(--color-st-blocked)" size="h-7 w-7" />
                : <span className={`h-7 w-7 rounded-full border-2 bg-ground ${now ? 'border-st-waiting' : 'border-slate-300'}`} />}
            </span>
            <span className="sm:mt-2 sm:block sm:text-center">
              <span className={`block text-sm ${now ? 'font-semibold text-slate-900' : ok ? 'text-slate-900' : 'text-slate-500'}`}>{ok ? s.done : s.todo}</span>
              <span className="block text-xs text-slate-600">{ok && s.who ? `${s.who}${s.at ? `, ${when(s.at)}` : ''}` : now ? (stopped ? statusText(status) : 'now') : ''}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}

function GatePanel({ gate, children }: { gate: Gate; children: React.ReactNode }) {
  if (gate.state === 'RELEASED' || gate.state === 'SUPERSEDED') {
    return (
      <section className={`rounded-lg border p-5 ${gate.state === 'RELEASED' ? 'border-st-released bg-emerald-50' : 'border-slate-200 bg-white'}`}>
        <h3 className="text-2xl font-semibold text-slate-900">{gate.state === 'RELEASED' ? 'Released' : 'Superseded by a newer release'}</h3>
        <p className="mt-1 text-xs text-slate-600">{gate.wording}</p>
      </section>
    )
  }
  return (
    <section className={`rounded-lg border p-5 ${gate.allowed ? 'border-emerald-400 bg-emerald-50' : 'border-slate-100 bg-white'}`}>
      <h3 className="font-semibold text-slate-900">{gate.allowed ? 'Release gate: all conditions met' : `Release gate: blocked (${gate.reasons.length})`}</h3>
      <ul className="mt-3 space-y-2 text-sm">
        {conditions(gate).map((c) => (
          <li key={c.title} className="flex gap-2.5">
            <Mark d={c.ok ? TICK : CROSS} color={c.ok ? 'var(--color-st-released)' : 'var(--color-st-blocked)'} />
            <span className="min-w-0">
              <span className="text-slate-900">{c.title}</span>
              {!c.ok && c.reasons.length === 0 && <span className="block text-xs text-slate-600">Not looked at yet</span>}
              {c.reasons.map((r) => <span key={r.code} title={r.code} className="block text-xs break-words text-slate-600">{r.message}</span>)}
            </span>
          </li>
        ))}
      </ul>
      {children}
      <p className="mt-3 text-xs text-slate-600">{gate.wording}</p>
    </section>
  )
}

function Ledger({ events, onError }: { events: LedgerEntry[] | null; onError: (m: string) => void }) {
  const [chain, setChain] = useState<ChainCheck | null>(null)
  const [busy, setBusy] = useState(false)
  return (
    <section className={PANEL}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold text-slate-900">Audit trail of this label</h3>
          <p className="text-xs text-slate-600">Each entry seals the one before it. The # is its place in the whole ledger; entries of other records fill the gaps.</p>
        </div>
        <button
          type="button" disabled={busy} className="rounded-md border border-slate-300 px-4 py-2 text-sm hover:border-accent hover:text-accent"
          onClick={() => {
            setBusy(true)
            setChain(null)
            verifyChain().then(setChain).catch((e: unknown) => onError(String(e))).finally(() => setBusy(false))
          }}
        >
          {busy ? 'Checking every entry…' : 'Verify chain'}
        </button>
      </div>
      {chain && (
        <div role="status" className={`rise mt-4 flex gap-3 rounded-md px-4 py-3 ${chain.ok ? 'bg-emerald-50' : 'bg-red-50'}`}>
          <Mark d={chain.ok ? TICK : CROSS} color={chain.ok ? 'var(--color-st-released)' : 'var(--color-st-blocked)'} size="h-7 w-7" />
          <p className="text-sm">
            <b className="block text-slate-900">{chain.ok ? `Chain intact (${chain.events_checked} events)` : `Chain broken at #${chain.first_bad_seq}: ${chain.problem}`}</b>
            <span className="text-xs text-slate-600">Limit: {chain.limitation}.</span>
          </p>
        </div>
      )}
      <ol className="mt-4 grid grid-cols-[repeat(auto-fill,minmax(11.5rem,1fr))] gap-y-5">
        {events?.map((e, i) => (
          <li key={e.seq} title={`${e.event_type}\n${e.event_hash}`} className="relative pt-5 pr-4">
            <span aria-hidden="true" className={`absolute top-[5px] right-0 left-0 h-0.5 transition-colors duration-500 ${chain?.ok ? 'bg-st-released' : 'bg-slate-200'}`} style={{ transitionDelay: `${i * 70}ms` }} />
            <span
              aria-hidden="true" className={`absolute top-0 left-0 h-3 w-3 rounded-full transition-colors duration-500 ${refused(e) ? 'bg-st-blocked' : chain?.ok ? 'bg-st-released' : 'bg-slate-400'}`}
              style={{ transitionDelay: `${i * 70}ms` }}
            />
            <span className="block text-sm text-slate-900">{eventText(e)}</span>
            <span className="block text-xs text-slate-600">{e.actor_id ?? 'system'}, {when(e.created_at)}</span>
            <span className="block font-mono text-[11px] text-slate-500">#{e.seq} {e.event_hash.replace('sha256:', '').slice(0, 10)}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}

interface Loaded { rev: string; detail: LabelDetail; gate: Gate | null; sigs: Signature[]; events: LedgerEntry[] | null }

export function ReviewEvidence() {
  const { me } = useSession()
  const [labels, setLabels] = useState<LabelSummary[]>([])
  const [loaded, setLoaded] = useState(false)
  const [rev, setRev] = useState(() => hashParam('rev') ?? '')
  const [data, setData] = useState<Loaded | null>(null)
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const ticket = useRef(0)

  const load = useCallback(() => {
    const mine = ++ticket.current // a slow answer for another label must not replace this one
    fetchLabels()
      .then((l) => {
        if (mine !== ticket.current) return
        const real = l.filter((x) => !x.sandbox)
        setLabels(real)
        setLoaded(true)
        if (!rev) setRev((real.find((x) => OPEN.has(x.status)) ?? real[0])?.revision_id ?? '')
      })
      .catch((e: unknown) => setMsg(String(e)))
    if (!rev) return
    Promise.all([
      fetchLabel(rev),
      fetchGate(rev).catch(() => null),
      fetchApprovals(rev).catch(() => []),
      me ? fetchAudit(rev).then((a) => a.events).catch(() => null) : null,
    ])
      .then(([detail, gate, sigs, events]) => { if (mine === ticket.current) setData({ rev, detail, gate, sigs, events }) })
      .catch((e: unknown) => { if (mine === ticket.current) setMsg(String(e)) })
  }, [rev, me])
  useEffect(load, [load])

  const shown = data?.rev === rev ? data : null
  const detail = shown?.detail
  const gate = shown?.gate ?? null
  const canRelease = me && (me.role === 'ENGINEER' || me.role === 'QA')
  const signed = {
    RA: shown?.sigs.findLast((s) => s.role === 'RA'),
    QA: shown?.sigs.findLast((s) => s.role === 'QA'),
  }
  const ended = detail?.status === 'RELEASED' || detail?.status === 'SUPERSEDED'
  const valid = (role: 'RA' | 'QA') =>
    signed[role]?.artifact_hash === detail?.artifact_hash &&
    (ended || !gate?.reasons.some((r) => r.code.startsWith(`STALE_${role}_`) || r.code === `${role}_NOT_AUTHORIZED`))

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2>Review &amp; Evidence</h2>
          <p className="mt-1 text-sm text-slate-600">
            Two people sign the same file. If the file, the rules, the product data or the wording change afterwards, their signatures no longer count.
          </p>
        </div>
        {me && rev && (
          <div className="flex flex-wrap gap-2">
            {gate?.state === 'RELEASED' && (
              <a href={printReadyUrl(rev)} className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-900 hover:border-accent hover:text-accent">Print-ready PDF</a>
            )}
            <a href={evidenceUrl(rev)} className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-900 hover:border-accent hover:text-accent">Download evidence pack</a>
          </div>
        )}
      </div>
      {loaded && labels.length === 0 && (
        <div className={`${PANEL} rise`}>
          <h3 className="text-xl font-semibold text-slate-900">No label is waiting for review</h3>
          <p className="mt-1 text-sm text-slate-600">Every label is in effect as approved. Describe a product change and the agents draft the labels that must change; they then wait here for the RA and QA signatures.</p>
          <a href="#agents" className="mt-4 inline-block rounded-md bg-slate-900 px-4 py-2 text-sm font-semibold text-white">Open Agent Run</a>
        </div>
      )}
      <div className={`${PANEL} space-y-5 ${labels.length === 0 ? 'hidden' : ''}`}>
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <select
            aria-label="Label revision" value={rev} className="max-w-full min-w-0 rounded border px-3 py-2 text-sm"
            onChange={(e) => {
              setMsg('')
              setRev(e.target.value)
            }}
          >
            <RevisionOptions labels={labels} selected={rev} />
          </select>
          {detail && <p className="text-lg font-semibold text-slate-900" title={detail.status}>{statusText(detail.status)}</p>}
        </div>
        {detail && <Progress key={rev} status={detail.status} list={steps(shown?.events ?? [], signed)} />}
      </div>
      {msg && <p role="status" className="rise rounded-md border border-slate-300 bg-white p-3 text-sm">{msg.replace('Error: ', '')}</p>}
      {detail && (
        <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[3fr_2fr]">
          <div className="min-w-0 space-y-4">
            <ElementTrace key={rev} detail={detail} />
            <details className="text-xs text-slate-600">
              <summary className="cursor-pointer">Full hashes</summary>
              <dl className="mt-2 space-y-1 font-mono break-all">
                <div>file {detail.artifact_hash}</div><div>rules {detail.ruleset_hash}</div><div>product data {detail.facts_hash}</div><div>wording {detail.phrase_hash}</div>
              </dl>
            </details>
          </div>
          <div className="min-w-0 space-y-4">
            {(['RA', 'QA'] as const).map((role) => (
              // keyed by signer + revision + state: one signer's reason can never carry over to the next
              <SignatureCard
                key={`${role}:${me?.user_id ?? ''}:${detail.revision_id}:${detail.status}`}
                role={role} detail={detail} signature={signed[role]} valid={valid(role)}
                canSign={me?.role === role && detail.status === `PENDING_${role}`}
                onDone={() => { setMsg(''); load() }}
              />
            ))}
            {gate && (
              <GatePanel gate={gate}>
                {canRelease && detail.status === 'APPROVED' && (
                  <button
                    type="button" disabled={busy} className="mt-4 w-full rounded-md bg-slate-900 px-4 py-3 font-semibold text-white disabled:opacity-50"
                    onClick={() => {
                      setMsg('')
                      setBusy(true)
                      releaseLabel(rev)
                        .then((r) =>
                          setMsg(
                            `Released${r.released_with?.length ? ` together with ${r.released_with.join(', ')}` : ''}` +
                              `${r.change_released ? '; every affected variant is now released (ECO closed)' : ''}.`,
                          ),
                        )
                        .catch((e: unknown) => setMsg(String(e)))
                        .finally(() => {
                          setBusy(false)
                          load()
                        })
                    }}
                  >
                    Release (gate-checked)
                  </button>
                )}
              </GatePanel>
            )}
            <p className="text-xs text-slate-600">Signatures here are Part 11-style demonstration controls on simulated accounts, not validated e-signatures.</p>
          </div>
        </div>
      )}
      {me ? shown && <Ledger events={shown.events} onError={setMsg} /> : <p className="text-sm text-slate-600">Sign in to see the audit trail.</p>}
    </section>
  )
}
