// FR-70 Impact Workspace: submit a change, see every affected variant with the reason why, and the
// where-used baseline side by side. Real API data only; nothing here is mocked.
import { useEffect, useMemo, useRef, useState } from 'react'
import { ChangePromptPanel } from './ChangePromptPanel'
import { SiblingImpact } from './SiblingImpact'
import { useSession } from '../components/session-context'
import { HANDOVER, type Handover } from '../api/forecast'
import { commitChange } from '../api/governance'
import { draftForChange, type DraftResult } from '../api/labels'
import {
  CLOSURE_ORDER,
  completeEuChange,
  fetchFactKeys,
  fetchProducts,
  fetchProposedRules,
  simulateChange,
  type AffectedVariant,
  type ClosureClass,
  type FactOut,
  type ImpactResponse,
  type ProposedRule,
} from '../api/changes'

const CLASS_STYLE: Record<ClosureClass, string> = {
  UNMET: 'bg-red-100 text-red-800 ring-red-300',
  ORPHAN_REVIEW: 'bg-amber-100 text-amber-900 ring-amber-300',
  VALUE_DRIFT: 'bg-orange-100 text-orange-900 ring-orange-300',
  JUSTIFICATION_DRIFT: 'bg-violet-100 text-violet-900 ring-violet-300',
  UNKNOWN: 'bg-slate-200 text-slate-800 ring-slate-400',
  JUDGMENT_REQUIRED: 'bg-sky-100 text-sky-900 ring-sky-300',
  CONFLICT: 'bg-rose-200 text-rose-900 ring-rose-400',
}

const DEMO_A = { type: 'facts', skus: 'all', set: { mri_safety: 'MR Conditional' } }

function parseValue(raw: string): unknown {
  const t = raw.trim()
  if (t === 'true') return true
  if (t === 'false') return false
  if (t === 'null') return null
  if (t !== '' && !Number.isNaN(Number(t))) return Number(t)
  return raw
}

function Chip({ cls, label }: { cls: ClosureClass; label: string }) {
  return (
    <span className={`mr-1 mb-1 inline-block rounded px-1.5 py-0.5 font-mono text-[11px] ring-1 ${CLASS_STYLE[cls]}`}>
      {label}
    </span>
  )
}

function groupKey(v: AffectedVariant): string {
  return JSON.stringify([v.market, v.pack_level, v.created, v.retired, v.value_changed,
    v.justification_changed, v.closure_after, v.printed_changes])
}

function ChangeForm({ productId, onSubmit, busy }: { productId: string; onSubmit: (c: Record<string, unknown>) => void; busy: boolean }) {
  const [snapshots, setSnapshots] = useState<Record<string, FactOut[]>>({})
  const [loadError, setLoadError] = useState('')
  const skus = Object.keys(snapshots)
  const [sku, setSku] = useState('all')
  const [factKey, setFactKey] = useState(productId === 'WR-83' ? 'has_lot_or_batch_number' : 'mri_safety')
  const [value, setValue] = useState(productId === 'WR-83' ? 'true' : 'MR Conditional')
  const [proposed, setProposed] = useState<ProposedRule[]>([])

  useEffect(() => {
    fetchProposedRules()
      .then((r) => setProposed(r.filter((p) => p.usable && p.change)))
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    let active = true
    fetchFactKeys(productId).then(r => { if (active) setSnapshots(r) })
      .catch(e => { if (active) setLoadError(String(e)) })
    return () => { active = false }
  }, [productId])

  const completeEu = completeEuChange(proposed)
  const facts = snapshots[sku === 'all' ? skus[0] ?? '' : sku] ?? []
  const current = facts.find((f) => f.key === factKey)
  const mixed = sku === 'all' && Object.values(snapshots).some(entries =>
    JSON.stringify(entries.find(f => f.key === factKey)?.value) !== JSON.stringify(current?.value))
  return (
    <div className="space-y-3 rounded-md border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center gap-2">
        {productId === 'CVC-7020' && <button
          type="button"
          disabled={busy}
          onClick={() => onSubmit(DEMO_A)}
          className="rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
        >
          Run Demo A: MR Unsafe → MR Conditional
        </button>}
        {productId === 'CVC-7020' && completeEu && <button
          type="button"
          disabled={busy}
          onClick={() => onSubmit(completeEu)}
          title="Adds the manufacturer, authorised representative, use-by date and medical device rules in one change"
          className="rounded bg-indigo-700 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
        >
          Complete the EU labels: add {(completeEu.rules as unknown[]).length} reviewed rules
        </button>}
        {loadError && <span role="alert">{loadError}</span>}
      </div>
      {productId === 'CVC-7020' && proposed.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-slate-600">Add one reviewed rule at a time</summary>
          <div className="mt-2 flex flex-wrap gap-2">
            {proposed.map((p) => (
              <button
                key={p.rule_file}
                type="button"
                disabled={busy}
                onClick={() => p.change && onSubmit(p.change)}
                title={`${p.title ?? ''} · ${p.citation ?? ''} · rule review: ${p.reviewer_kind ?? ''}`}
                className="rounded border border-indigo-700 px-3 py-1.5 text-sm font-medium text-indigo-800 disabled:opacity-50"
              >
                Add reviewed rule {p.rule}
              </button>
            ))}
          </div>
        </details>
      )}
      <div className="flex flex-wrap items-end gap-2 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">SKU</span>
          <select aria-label="SKU" value={sku} onChange={(e) => setSku(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
            <option value="all">all SKUs</option>
            {skus.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Fact</span>
          <select aria-label="Fact" value={factKey} onChange={(e) => setFactKey(e.target.value)} className="rounded border border-slate-300 px-2 py-1 font-mono">
            {facts.map((f) => (
              <option key={f.key} value={f.key}>{f.key}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">
            New value (now: <span className="font-mono">{mixed ? 'varies by SKU' : JSON.stringify(current?.value)}</span>)
          </span>
          <input value={value} onChange={(e) => setValue(e.target.value)} className="w-64 rounded border border-slate-300 px-2 py-1 font-mono" />
        </label>
        <button
          type="button"
          disabled={busy || !current}
          onClick={() => onSubmit({ type: 'facts', skus: sku === 'all' ? 'all' : [sku], set: { [factKey]: parseValue(value) } })}
          className="rounded border border-slate-400 px-3 py-1.5 font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-50"
        >
          Simulate
        </button>
      </div>
      <p className="text-xs text-slate-500">
        Simulation is read-only: approved facts, rules and labels are not changed. Values: true / false / null / numbers / text.
      </p>
    </div>
  )
}

function VariantGroup({ variants, result }: { variants: AffectedVariant[]; result: ImpactResponse }) {
  const v = variants[0]
  if (!v) return null
  const newSet = new Set(v.new_issues.map(([c, k]) => `${c}:${k}`))
  const flagged = result.where_used_baseline.flagged[v.variant_id] ?? []
  const notFindable = result.where_used_baseline.new_elements_not_findable[v.variant_id] ?? []
  return (
    <div className="rounded-md border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2">
        <div className="text-sm font-medium text-slate-900">
          {v.market} · {v.pack_level} · {variants.length} variant{variants.length > 1 ? 's' : ''}
        </div>
        <div className="truncate pl-4 text-xs text-slate-500">{variants.map((x) => x.variant_id).join(', ')}</div>
      </div>
      <div className="grid gap-4 p-4 md:grid-cols-2">
        <div className="space-y-2 text-sm">
          <div className="text-xs font-semibold tracking-wide text-slate-500">VARIANTSAFE (compiled obligations)</div>
          {v.created.length > 0 && <p><span className="text-slate-500">New requirements:</span> <span className="font-mono">{v.created.join(', ')}</span></p>}
          {v.retired.length > 0 && <p><span className="text-slate-500">No longer required:</span> <span className="font-mono">{v.retired.join(', ')}</span></p>}
          {v.value_changed.length > 0 && <p><span className="text-slate-500">Value changed:</span> <span className="font-mono">{v.value_changed.join(', ')}</span></p>}
          {v.justification_changed.length > 0 && <p><span className="text-slate-500">Justification changed:</span> <span className="font-mono">{v.justification_changed.join(', ')}</span></p>}
          {Object.entries(v.printed_changes ?? {}).map(([element, fields]) => (
            <div key={element}>
              {Object.entries(fields).map(([field, [before, after]]) => (
                <p key={field}>
                  <span className="text-slate-500">{field} · {element}</span>{' '}
                  {before || 'absent'} → {after || 'absent'}
                </p>
              ))}
            </div>
          ))}
          <div>
            {CLOSURE_ORDER.flatMap((cls) =>
              (v.closure_after[cls] ?? []).map((key) => (
                <Chip key={`${cls}:${key}`} cls={cls} label={`${cls} ${key}${newSet.has(`${cls}:${key}`) ? '' : ' (pre-existing)'}`} />
              )),
            )}
          </div>
          {v.why.length > 0 && (
            <details className="text-xs text-slate-600">
              <summary className="cursor-pointer">Why? (rules and citations)</summary>
              <ul className="mt-1 space-y-1">
                {v.why.map((w) => (
                  <li key={w.element_key}>
                    <span className="font-mono">{w.element_key}</span> ← {w.rules.join(', ')} · {w.citations.join(' | ')} · facts: {w.fact_keys.join(', ')}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
        <div className="space-y-2 border-t border-slate-100 pt-3 text-sm md:border-t-0 md:border-l md:pt-0 md:pl-4">
          <div className="text-xs font-semibold tracking-wide text-slate-500">WHERE-USED BASELINE (existing content only)</div>
          {flagged.length > 0 ? (
            <p><span className="text-slate-500">Flags existing elements:</span> <span className="font-mono">{flagged.join(', ')}</span></p>
          ) : (
            <p className="text-red-700">Did not flag this variant.</p>
          )}
          {notFindable.length > 0 && (
            <p className="text-red-700">
              Cannot name new requirements that exist on no label: <span className="font-mono">{notFindable.join(', ')}</span>
            </p>
          )}
        </div>
      </div>
    </div>
  )
}

export function ImpactWorkspace() {
  const { me } = useSession()
  const canDraft = me?.role === 'ENGINEER' // the API allows drafting to ENGINEER only
  const [products, setProducts] = useState<{id: string; family: string}[]>([])
  const [productId, setProductId] = useState('CVC-7020')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ImpactResponse | null>(null)
  const [drafts, setDrafts] = useState<DraftResult[] | null>(null)
  const [committed, setCommitted] = useState<string | null>(null)
  const [fromForecast, setFromForecast] = useState(() => JSON.parse(sessionStorage.getItem(HANDOVER) ?? 'null') as Handover | null)

  // The result stands below the forms: bring it into view.
  const summary = useRef<HTMLDivElement>(null)
  useEffect(() => { if (result) summary.current?.scrollIntoView({ block: 'start' }) }, [result])

  useEffect(() => { fetchProducts().then(setProducts).catch(e => setError(String(e))) }, [])

  const groups = useMemo(() => {
    const map = new Map<string, AffectedVariant[]>()
    for (const v of result?.affected ?? []) {
      const k = groupKey(v)
      map.set(k, [...(map.get(k) ?? []), v])
    }
    return [...map.values()]
  }, [result])

  const dropForecast = () => {
    sessionStorage.removeItem(HANDOVER)
    setFromForecast(null)
  }

  const run = (change: Record<string, unknown>, product = productId, promptId?: string) => {
    dropForecast()
    setProductId(product)
    setBusy(true)
    setError(null)
    setDrafts(null)
    setCommitted(null)
    setResult(null)
    simulateChange(change, product, promptId)
      .then((r) => {
        setResult(r)
        localStorage.setItem('lastChangeId', r.change_id)
      })
      .catch((e: unknown) => setError(String(e)))
      .finally(() => setBusy(false))
  }

  // One click by the person who looked at the impact: commit it, then draft every affected label.
  const confirmAndDraft = async (changeId: string) => {
    setBusy(true)
    setError(null)
    try {
      const c = await commitChange(changeId)
      setCommitted(c.eco_id)
      setDrafts((await draftForChange(changeId)).revisions)
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }
  const blocked = drafts?.filter((d) => d.blocked_reason) ?? []
  const rendered = drafts?.filter((d) => !d.blocked_reason) ?? []

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Impact Workspace</h2>
        <p className="text-sm text-slate-600">
          Checks each variant for changes to its requirements and printed content.
        </p>
      </div>
      {fromForecast && (
        <div className="flex flex-wrap items-center gap-3 rounded-md border border-accent bg-white p-4 text-sm">
          <span className="mr-auto">
            From the forecast: <b className="text-slate-900">{fromForecast.title}</b>. Checking the impact records it as a proposed change; no label changes yet.
          </span>
          <button type="button" disabled={busy} onClick={dropForecast} className="rounded border border-slate-400 px-3 py-1.5">Discard</button>
          <button type="button" disabled={busy} onClick={() => run(fromForecast.change, fromForecast.product)} className="rounded bg-slate-900 px-3 py-1.5 font-medium text-white disabled:opacity-50">
            Check the impact
          </button>
        </div>
      )}
      <ChangePromptPanel busy={busy} onCheck={(p) => { if (p.change && p.product_id) run(p.change, p.product_id, p.id) }} />
      <label>Product family <select disabled={busy} value={productId} onChange={e => {
        setProductId(e.target.value)
        setResult(null)
        setDrafts(null)
        setCommitted(null)
        setError(null)
        localStorage.removeItem('lastChangeId')
      }}>
        {products.map(p => <option key={p.id} value={p.id}>{p.family} ({p.id})</option>)}
      </select></label>
      <ChangeForm key={productId} productId={productId} onSubmit={(c) => run(c)} busy={busy} />
      {productId === 'CVC-7020' && <SiblingImpact />}
      {busy && <p className="text-sm text-slate-500">Working…</p>}
      {error && <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      {result && (
        <>
          <div ref={summary} className="flex flex-wrap gap-x-6 gap-y-1 rounded-md border border-slate-200 bg-white p-3 text-sm">
            <span><b>{result.affected.length}</b> of {result.variant_count} variants affected</span>
            <span><b>{result.unaffected_variant_ids.length}</b> unaffected</span>
            <span>
              Open questions for an expert: <b>{result.requires_human_review ? 'yes' : 'none'}</b>
            </span>
            {result.affected.length > 0 && <span>Every changed label still needs RA and QA sign-off</span>}
            <span className="text-slate-500">where-used missed {result.where_used_baseline.variants_missed.length} affected variant(s)</span>
            <span className="font-mono text-xs text-slate-500">{result.change_id} · {result.impact_hash.slice(0, 19)}…</span>
            {result.affected.length > 0 && !committed && result.missing_wording.length === 0 && canDraft && (
              <button
                type="button"
                disabled={busy}
                title="Commits this impact (opens an ECO record) and drafts every affected label"
                onClick={() => void confirmAndDraft(result.change_id)}
                className="ml-auto rounded bg-emerald-700 px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
              >
                Confirm change and draft {result.affected.length} labels
              </button>
            )}
            {result.affected.length > 0 && !committed && result.missing_wording.length === 0 && (
              <button
                type="button"
                disabled={busy}
                title="Confirms this computed impact and opens an ECO record (ENGINEER or RA)"
                onClick={() => {
                  setBusy(true)
                  commitChange(result.change_id)
                    .then((c) => setCommitted(c.eco_id))
                    .catch((e: unknown) => setError(String(e)))
                    .finally(() => setBusy(false))
                }}
                className={`rounded border border-slate-400 px-2 py-0.5 text-xs font-medium hover:bg-slate-100 ${canDraft ? '' : 'ml-auto'}`}
              >
                Commit impact (open ECO)
              </button>
            )}
            {committed && <span className="ml-auto text-xs text-emerald-800">Committed · {committed}</span>}
            {result.affected.length > 0 && committed && !drafts && (
              <button
                type="button"
                disabled={busy || !canDraft}
                title={canDraft ? undefined : 'Only an engineer drafts labels'}
                onClick={() => {
                  setBusy(true)
                  draftForChange(result.change_id)
                    .then((d) => setDrafts(d.revisions))
                    .catch((e: unknown) => setError(String(e)))
                    .finally(() => setBusy(false))
                }}
                className="rounded border border-slate-400 px-2 py-0.5 text-xs font-medium hover:bg-slate-100 disabled:opacity-50"
              >
                Draft labels for affected variants
              </button>
            )}
          </div>
          {result.missing_wording.length > 0 && (
            <div className="space-y-1 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
              <p className="font-medium">
                These labels need wording the phrase library does not have yet. Draft it, have an RA approve it, then
                check the affected labels again. The change cannot be confirmed before.
              </p>
              <ul className="list-disc pl-5 text-xs">
                {result.missing_wording.map((w) => (
                  <li key={`${w.phrase_key}-${w.language}`}>
                    <span className="font-mono">{w.phrase_key}</span> in {w.language} ({w.variants.length} labels)
                    {w.needs_english_first ? ' · after the English text is approved' : ''}{' · '}
                    <a className="underline" href={`#wording?phrase=${w.phrase_key}&lang=${w.language}`}>open in the Wording Assistant</a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {(result.ifu_impact ?? []).length > 0 && (
            <div className="space-y-1 rounded-md border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
              <p className="font-medium">
                Instructions for use: {result.ifu_impact!.length} approved IFU document(s) must be revised too.
              </p>
              <ul className="list-disc pl-5 text-xs">
                {result.ifu_impact!.map((d) => (
                  <li key={d.document}>
                    <span className="font-mono">IFU {d.document}</span>
                    {Object.entries(d.closure_after).map(([kind, keys]) => ` · ${kind}: ${keys.join(', ')}`).join('')}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {(result.udi_di_impact ?? []).length > 0 && (
            <div className="space-y-1 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
              <p className="font-medium">
                New UDI-DI: {result.udi_di_impact!.filter((u) => u.status === 'NEW_UDI_DI_REQUIRED').length} pack(s) need a new device identifier,{' '}
                {result.udi_di_impact!.filter((u) => u.status === 'UNKNOWN').length} cannot be decided,{' '}
                {result.udi_di_impact!.filter((u) => u.status === 'REVIEW_REQUIRED').length} need a regulatory decision (MDR Annex VI Part C 3.9). The check never assigns a GTIN.
              </p>
              <ul className="list-disc pl-5 text-xs">
                {result.udi_di_impact!.map((u) => (
                  <li key={`${u.sku}:${u.pack_level}`}>
                    <span className="font-mono">{u.sku} {u.pack_level}</span>: {u.status.replaceAll('_', ' ').toLowerCase()} · {u.elements.join(', ')}
                    {u.gtin_after && u.gtin_after !== u.gtin_before ? ` · new GTIN ${u.gtin_after}` : ''}
                  </li>
                ))}
              </ul>
              <p className="text-xs">A new UDI-DI is a number the manufacturer assigns; LabelTwin does not invent one. The labels keep the old GTIN until you assign it.</p>
            </div>
          )}
          {blocked.length > 0 && (
            <div className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              {blocked.length} label(s) could not be drafted:
              <ul className="list-disc pl-5">
                {blocked.map((d) => <li key={d.revision_id}><span className="font-mono">{d.variant_id}</span>: {d.blocked_reason}</li>)}
              </ul>
            </div>
          )}
          {drafts && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs">
              {rendered.length} drafts rendered:{' '}
              {rendered.map((d) => (
                <a key={d.revision_id} href={`#studio?rev=${d.revision_id}`} className="mr-2 font-mono underline">{d.variant_id}</a>
              ))}
            </div>
          )}
          {groups.length === 0 && <p className="text-sm text-slate-600">This change affects neither the selected requirements nor the printed content of any variant.</p>}
          {groups.map((g) => (
            <VariantGroup key={g[0]?.variant_id} variants={g} result={result} />
          ))}
          {result.unaffected_variant_ids.length > 0 && (
            <details className="text-xs text-slate-600">
              <summary className="cursor-pointer">Unaffected variants ({result.unaffected_variant_ids.length})</summary>
              <p className="mt-1 font-mono">{result.unaffected_variant_ids.join(', ')}</p>
            </details>
          )}
        </>
      )}
    </section>
  )
}
