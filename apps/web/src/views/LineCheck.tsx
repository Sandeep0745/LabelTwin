// Line check (ADR-025, review fix 7): SIMULATED line-side scan. A planner (engineer/QA) issues a
// work order that pins the released revision in effect on its date; the operator prints the job
// and scans a pack; ACCEPT, REVIEW_REQUIRED (artwork not confirmed) or HOLD, with reasons, is written
// to the audit trail. Blocking reasons take precedence over review reasons. Not line clearance.
import { useEffect, useState } from 'react'
import { fetchLabels, fetchVariants, type Variant } from '../api/labels'
import {
  createWorkOrder,
  fetchWorkOrder,
  fetchWorkOrders,
  printJobUrl,
  scanPack,
  scanPair,
  type PairResult,
  type ScanResult,
  type WorkOrder,
  type WorkOrderEvent,
} from '../api/manufacturing'
import { CaptureDownload, LineCamera } from '../components/LineCamera'
import { useSession } from '../components/session-context'

export function LineCheck() {
  const { me } = useSession()
  const [variants, setVariants] = useState<Variant[]>([])
  // Only packs with released LabelTwin artwork can get a work order (the API refuses the rest).
  const [released, setReleased] = useState<Set<string> | null>(null)
  const [variant, setVariant] = useState('CVC-7020-15-1L:unit:US-en')
  const [lot, setLot] = useState('DEMO-LOT-001')
  const [effective, setEffective] = useState(() => new Date().toISOString().slice(0, 10))
  const [orders, setOrders] = useState<WorkOrder[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [events, setEvents] = useState<WorkOrderEvent[]>([])
  const [result, setResult] = useState<ScanResult | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  const refresh = (id: string | null = selected) => {
    fetchWorkOrders().then(setOrders).catch((e: unknown) => setMsg(String(e)))
    if (id) fetchWorkOrder(id).then((w) => setEvents(w.events)).catch(() => undefined)
  }
  useEffect(() => {
    fetchVariants().then(setVariants).catch(() => undefined)
    fetchLabels(200)
      .then((ls) => setReleased(new Set(ls.filter((l) => l.status === 'RELEASED' && !l.sandbox).map((l) => l.variant_id))))
      .catch(() => setReleased(new Set()))
    refresh(null)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const packs = variants.filter((v) => released?.has(v.variant_id))
  const chosen = packs.some((v) => v.variant_id === variant) ? variant : (packs[0]?.variant_id ?? '')
  const issue = () => {
    const v = variants.find((x) => x.variant_id === chosen)
    if (!v) return
    setMsg(null)
    createWorkOrder({ sku: v.sku, pack_level: v.pack_level, market: v.market, language: v.language, lot, effective_date: effective })
      .then((w) => {
        setSelected(w.work_order_id)
        setResult(null)
        refresh(w.work_order_id)
      })
      .catch((e: unknown) => setMsg(String(e)))
  }
  const choose = (id: string) => {
    setSelected(id)
    setResult(null)
    refresh(id)
  }
  const scan = (file: File | undefined) => {
    if (!file || !selected) return
    setMsg(null)
    scanPack(selected, file)
      .then((r) => {
        setResult(r)
        refresh(selected)
      })
      .catch((e: unknown) => setMsg(String(e)))
  }

  const current = orders.find((o) => o.work_order_id === selected)
  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">
          Line check <span className="ml-2 rounded bg-amber-200 px-2 py-0.5 text-xs font-semibold text-amber-900">SIMULATED · not line clearance</span>
        </h2>
        <p className="text-sm text-slate-600">
          A work order pins the released artwork revision in effect on its date. The print job adds a revision code outside the label, because two
          revisions share one GS1 barcode. The operator scans a pack; LabelTwin reads both codes from the pixels and accepts or holds it. Every
          work order and scan is in the audit trail.
        </p>
      </div>

      {released !== null && packs.length === 0 && (
        <div className="space-y-1 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <div className="font-semibold">No label has released LabelTwin artwork yet, so there is nothing to print or scan.</div>
          <p>A work order pins released artwork, and the seeded labels are data only. To release one:</p>
          <ol className="list-decimal space-y-0.5 pl-5">
            <li>Label Studio (engineer): draft a label, for example CVC-7020-20-1L:unit:US-en.</li>
            <li>Validation: Verify it.</li>
            <li>Review &amp; Evidence: sign as RA, then as QA, then Release (QA).</li>
          </ol>
          <p className="text-xs">
            Or, before a demo, the project owner can run <code className="font-mono">uv run python scripts/dev.py demo-release</code>: it
            releases the 7 Fr reference pouch through the same gate with the demo accounts, and its sign-offs say so.
          </p>
        </div>
      )}
      <div className="flex flex-wrap items-end gap-2 rounded-md border border-slate-200 bg-white p-4 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500" title="Only labels with released LabelTwin artwork are listed">Pack (label)</span>
          <select
            value={chosen}
            onChange={(e) => setVariant(e.target.value)}
            disabled={packs.length === 0}
            className="rounded border border-slate-300 px-2 py-1 font-mono"
          >
            {packs.length === 0 && <option value="">{released === null ? 'Loading…' : 'none released yet'}</option>}
            {packs.map((v) => (
              <option key={v.variant_id}>{v.variant_id}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Lot</span>
          <input aria-label="Lot" value={lot} onChange={(e) => setLot(e.target.value)} className="w-36 rounded border border-slate-300 px-2 py-1 font-mono" />
        </label>
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Effective date</span>
          <input aria-label="Effective date" type="date" value={effective} onChange={(e) => setEffective(e.target.value)} className="rounded border border-slate-300 px-2 py-1" />
        </label>
        <button
          type="button"
          onClick={issue}
          disabled={!me || !['ENGINEER', 'QA'].includes(me.role) || !chosen}
          className="rounded bg-slate-900 px-3 py-1.5 font-medium text-white disabled:opacity-40"
          title="Engineer or QA issues work orders"
        >
          Issue work order
        </button>
      </div>

      <div className="grid gap-4 md:grid-cols-[16rem_1fr]">
        <ul className="space-y-1 text-sm">
          {orders.map((o) => (
            <li key={o.work_order_id}>
              <button
                type="button"
                onClick={() => choose(o.work_order_id)}
                className={`w-full rounded border px-2 py-1 text-left font-mono text-xs ${o.work_order_id === selected ? 'border-slate-900 bg-slate-100' : 'border-slate-200 bg-white'}`}
              >
                {o.work_order_id} · {o.variant_id} · {o.effective_date}
              </button>
            </li>
          ))}
          {orders.length === 0 && <li className="text-xs text-slate-500">No work orders yet.</li>}
        </ul>

        {current && (
          <div className="space-y-3 rounded-md border border-slate-200 bg-white p-4 text-sm">
            <div className="font-mono text-xs text-slate-700">
              {current.variant_id} · GTIN {current.gtin} · lot {current.lot} · effective {current.effective_date} · revision {current.expected_revision_id}
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <a href={printJobUrl(current.work_order_id)} target="_blank" rel="noreferrer" className="rounded border border-slate-400 px-2 py-1 text-xs font-medium">
                Open print job (PDF)
              </a>
              <label className="text-xs">
                <span className="mr-2">Scan a pack (PDF or PNG):</span>
                <input
                  aria-label="Scan pack file"
                  type="file"
                  accept=".pdf,.png"
                  disabled={me?.role !== 'OPERATOR'}
                  onChange={(e) => scan(e.target.files?.[0])}
                />
              </label>
              {me?.role !== 'OPERATOR' && <span className="text-xs text-slate-500">Sign in as the operator to scan.</span>}
            </div>
            {current.contents && <PairCheck key={current.work_order_id} order={current} enabled={me?.role === 'OPERATOR'} refresh={() => refresh(current.work_order_id)} />}
            {result && (
              <div className={`rounded p-3 ${OUTCOME_STYLE[result.outcome]}`}>
                <div className="font-semibold">{OUTCOME_TEXT[result.outcome]}</div>
                <ul className="mt-1 list-disc pl-5 text-xs">
                  {result.reasons.map((r) => (
                    <li key={r.code}>
                      <span className="font-mono">{r.code}</span>
                      {r.severity === 'review' ? ' (review)' : ''}: {r.message}
                    </li>
                  ))}
                </ul>
                {result.artwork && (
                  <div className="mt-1 text-xs">
                    artwork comparison: <span className="font-mono">{result.artwork.status}</span>
                    {result.artwork.diff_fraction != null ? ` (${(result.artwork.diff_fraction * 100).toFixed(2)}% of the label area differs)` : ''}
                  </div>
                )}
                <div className="mt-2 font-mono text-xs text-slate-600">
                  decoded GS1 {JSON.stringify(result.decoded.product)} · revision code {result.decoded.revision_code?.revision_id ?? 'none'}
                </div>
              </div>
            )}
            <div>
              <div className="text-xs font-semibold text-slate-700">Audit trail for this work order</div>
              <ul className="mt-1 space-y-0.5 font-mono text-xs">
                {events.map((e) => (
                  <li key={e.seq}>
                    #{e.seq} {e.event_type} by {e.actor_id} at {e.created_at.slice(0, 19)}
                    {Array.isArray(e.payload.reasons) && e.payload.reasons.length > 0 ? ` (${(e.payload.reasons as string[]).join(', ')})` : ''}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>
      {msg && <p className="text-sm text-red-700">{msg}</p>}
    </section>
  )
}

const OUTCOME_STYLE: Record<ScanResult['outcome'], string> = {
  ACCEPT: 'bg-emerald-50 ring-1 ring-emerald-300',
  REVIEW_REQUIRED: 'bg-amber-50 ring-1 ring-amber-300',
  HOLD: 'bg-red-50 ring-1 ring-red-300',
}

const OUTCOME_TEXT: Record<ScanResult['outcome'], string> = {
  ACCEPT: 'ACCEPT: pack matches the work order, the current revision and the approved artwork',
  REVIEW_REQUIRED: 'REVIEW REQUIRED: identity checks passed, but the visible artwork is not confirmed; route to visual review',
  HOLD: 'HOLD',
}

function PairCheck({ order, enabled, refresh }: { order: WorkOrder; enabled: boolean; refresh: () => void }) {
  const [pouch, setPouch] = useState<File>()
  const [carton, setCarton] = useState<File>()
  const [token, setToken] = useState<File>()
  const [full, setFull] = useState(true)
  const [source, setSource] = useState('digital')
  const [result, setResult] = useState<PairResult>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit() {
    if (!pouch || !carton || (full && !token) || busy) return
    setBusy(true)
    setError('')
    setResult(undefined)
    try {
      setResult(await scanPair(order.work_order_id, pouch, carton, source, full ? token : undefined))
      refresh()
    } catch (err) { setError(String(err)) }
    finally { setBusy(false) }
  }
  return <fieldset disabled={!enabled || busy} className="grid gap-2 rounded border p-3">
    <legend className="font-semibold">Packaging identity check</legend>
    <label>Check scope <select value={full ? "full" : "pair"} onChange={e => {setFull(e.target.value === "full"); setResult(undefined)}}><option value="full">Product token, printed pouch gauge and pack barcodes</option><option value="pair">Pouch and carton barcodes only</option></select></label>
    <p>Check one pouch against carton {order.gtin}. Expected pouch GTIN {order.contents?.unit_gtin} · {order.contents?.units_per_carton} per carton. Expected expiry (YYMMDD) {order.contents?.expiry_ai17 ?? "see work order"}.</p>
    {enabled && <LineCamera full={full} onCapture={(slot, file) => {
      if (slot === 'pouch') setPouch(file)
      else if (slot === 'carton') setCarton(file)
      else setToken(file)
      setResult(undefined)
    }} />}
    <label>Pouch scan <input type="file" accept=".pdf,.png" onChange={e => { setPouch(e.target.files?.[0]); setResult(undefined) }} /></label>
    <label>Carton scan <input type="file" accept=".pdf,.png" onChange={e => { setCarton(e.target.files?.[0]); setResult(undefined) }} /></label>
    {full && <label>Mock product token <input type="file" accept=".pdf,.png" onChange={e => { setToken(e.target.files?.[0]); setResult(undefined) }} /></label>}
    <div className="flex flex-wrap gap-3"><CaptureDownload file={pouch} /><CaptureDownload file={carton} />{full && <CaptureDownload file={token} />}</div>
    <label>Source <select value={source} onChange={e => { setSource(e.target.value); setResult(undefined) }}>
      <option value="digital">Digital proof or generated capture</option><option value="printed_capture">Scan of a physical print</option>
    </select></label>
    <button type="button" disabled={!pouch || !carton || (full && !token) || busy} onClick={submit} className="justify-self-start rounded border px-3 py-1 disabled:opacity-40">Check identity</button>
    {result && <div role="status" className="space-y-1 rounded bg-slate-50 p-3">
      <p><strong>{result.outcome}</strong> · {result.scope}</p>
      <p>Pouch GTIN {result.decoded.pouch.product?.['01'] ?? 'unreadable'} · Carton GTIN {result.decoded.carton.product?.['01'] ?? 'unreadable'}</p>
      <p>Pouch expiry {result.decoded.pouch.product?.['17'] ?? 'absent'} · Carton expiry {result.decoded.carton.product?.['17'] ?? 'absent'}</p>
      {result.decoded.mock_product && <p>Mock product {result.decoded.mock_product.sku ?? 'unreadable'} · Printed pouch gauge {result.decoded.pouch.gauge_fr == null ? 'unreadable' : result.decoded.pouch.gauge_fr + ' Fr'}</p>}
      {result.reasons.length > 0 && <ul className="list-disc pl-5">{result.reasons.map(reason => <li key={reason}>{reason.replaceAll('_', ' ').toLowerCase()}</li>)}</ul>}
    </div>}
    {error && <p role="alert">{error}</p>}
  </fieldset>
}
