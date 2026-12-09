// One of the two signatures: waiting, being signed, or signed. Part 11-style demonstration control.
import { useState } from 'react'
import { decide, type Signature } from '../api/governance'
import type { LabelDetail } from '../api/labels'
import { Fingerprint } from './Fingerprint'
import { DECISION, stepsDone, when } from './review-text'

const TASK = { RA: 'Regulatory affairs: is the content right?', QA: 'Quality: is the checked file in order?' }

function SignForm({ detail, role, onDone }: { detail: LabelDetail; role: 'RA' | 'QA'; onDone: () => void }) {
  const [decision, setDecision] = useState('APPROVE')
  const [reason, setReason] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  return (
    <form
      className="mt-4 space-y-3 text-sm"
      onSubmit={(e) => {
        e.preventDefault()
        if (busy) return
        setBusy(true)
        setError('')
        decide(detail.revision_id, { decision, reason, password, artifact_hash: detail.artifact_hash ?? '' })
          .then(onDone)
          .catch((err: unknown) => setError(String(err).replace('Error: ', '')))
          .finally(() => {
            setPassword('')
            setBusy(false)
          })
      }}
    >
      <div role="radiogroup" aria-label="Decision" className="flex flex-wrap gap-1.5">
        {Object.entries(DECISION).map(([id, name]) => (
          <button
            key={id} type="button" role="radio" aria-checked={decision === id} onClick={() => setDecision(id)}
            className={`rounded-full border px-3 py-1 text-xs ${decision === id ? 'border-accent bg-accent font-semibold text-accent-ink' : 'border-slate-300 text-slate-700 hover:border-accent'}`}
          >
            {name}
          </button>
        ))}
      </div>
      <input aria-label="Reason" required minLength={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why do you decide this?" className="w-full rounded border px-3 py-2" />
      <div className="flex gap-2">
        <input aria-label="Re-enter password" required type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Your password again" className="min-w-0 flex-1 rounded border px-3 py-2" />
        <button type="submit" disabled={busy} className="rounded-md bg-slate-900 px-6 py-2 font-semibold text-white disabled:opacity-50">{busy ? 'Signing…' : 'Sign'}</button>
      </div>
      <p className="text-xs text-slate-600">You sign as {role}, for exactly the file with this fingerprint.</p>
      {error && <p role="alert" className="rounded-md bg-red-50 p-2 text-red-800">{error}</p>}
    </form>
  )
}

export function SignatureCard({ role, detail, signature, valid, canSign, onDone }: {
  role: 'RA' | 'QA'
  detail: LabelDetail
  signature: Signature | undefined // the newest one of this role
  valid: boolean // false: it no longer counts, the server says why in the gate
  canSign: boolean // it is this role's turn and the signed-in person has it
  onDone: () => void
}) {
  const turn = detail.status === `PENDING_${role}`
  const open = turn || !signature
  const good = !open && valid && signature.decision === 'APPROVE'
  return (
    <section
      aria-label={`${role} signature`}
      className={`rounded-lg border p-5 transition-colors ${good ? 'border-emerald-400 bg-emerald-50' : turn ? 'border-dashed border-st-waiting bg-white' : open ? 'border-dashed border-slate-300 bg-slate-50' : 'border-red-300 bg-red-50'}`}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-2xl font-semibold text-slate-900">{role}</h3>
          <p className="text-xs text-slate-600">{TASK[role]}</p>
        </div>
        {open
          ? turn && <Fingerprint hash={detail.artifact_hash} size={48} quiet={!canSign} />
          : <span className="cell-hit"><Fingerprint hash={signature.artifact_hash} size={64} quiet={!good} /></span>}
      </div>
      {open ? (
        canSign ? <SignForm detail={detail} role={role} onDone={onDone} /> : (
          <p className={`mt-3 text-sm ${turn ? 'text-amber-900' : 'text-slate-600'}`}>
            {turn ? `Waiting for this signature. Sign in as ${role} to sign.` : role === 'QA' ? 'Comes after the RA signature.' : 'Comes after the check. '}
            {role === 'RA' && !turn && stepsDone(detail.status) === 1 && <a href={`#validation?rev=${detail.revision_id}`} className="text-accent underline">Check this label</a>}
          </p>
        )
      ) : (
        <div className="rise mt-2 text-sm">
          <p className="text-slate-900">
            <b>{good ? 'Signed' : `${DECISION[signature.decision] ?? signature.decision}${valid ? '' : ', no longer counts'}`}</b> by {signature.display_name ?? signature.actor_id}
            {signature.signed_at_utc && <>, {when(signature.signed_at_utc)}</>}
          </p>
          <p className="mt-1 text-slate-800">“{signature.reason}”</p>
          <p className="mt-2 text-xs text-slate-600">{signature.meaning}</p>
          <p className="mt-1 text-xs text-slate-600">
            {signature.artifact_hash === detail.artifact_hash ? 'Same fingerprint as this label.' : 'This was another file than the label shown here.'}
          </p>
        </div>
      )}
    </section>
  )
}
