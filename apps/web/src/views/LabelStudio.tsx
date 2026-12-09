// FR-71 Label Studio: draft a label for a variant (optionally after a simulated change), view the
// real rendered artwork and its redline, and see which content is still a draft.
// FR-66: an optional plain-language request can fill in the form (LabelPromptPanel).
// FR-67: optional layout suggestions for the chosen label (LayoutPanel).
import { useEffect, useRef, useState } from 'react'
import { DesignReview } from './DesignReview'
import { LabelPromptPanel } from './LabelPromptPanel'
import { LayoutPanel } from './LayoutPanel'
import { useSession } from '../components/session-context'
import type { LabelPrompt } from '../api/labelPrompts'
import type { LayoutSuggestion } from '../api/layouts'
import {
  artworkUrl,
  draftLabel,
  fetchLabel,
  fetchVariants,
  hashParam,
  redlineUrl,
  type LabelDetail,
  type Variant,
} from '../api/labels'

function fmt(value: unknown): string {
  if (value && typeof value === 'object') {
    const v = value as Record<string, unknown>
    if ('phrase_key' in v) return `phrase ${String(v.phrase_key)} (${String(v.language)})`
    if ('symbol_key' in v) return `symbol ${String(v.symbol_key)} (project drawing)`
  }
  return value === null ? '—' : String(value)
}

export function LabelStudio() {
  const proposal = hashParam('proposal')
  const sibling = hashParam('sibling')
  if (proposal && sibling) return <DesignReview key={proposal + sibling} proposal={proposal} sibling={sibling} />
  return <RevisionStudio />
}

function RevisionStudio() {
  const [variants, setVariants] = useState<Variant[]>([])
  const [variantId, setVariantId] = useState(() => hashParam('variant') ?? 'CVC-7020-15-1L:unit:US-en')
  const [changeId, setChangeId] = useState(() => localStorage.getItem('lastChangeId') ?? '')
  const [label, setLabel] = useState<LabelDetail | null>(null)
  const [showRedline, setShowRedline] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [prompt, setPrompt] = useState<LabelPrompt | null>(null)
  const drafted = useRef<HTMLDivElement>(null)
  const [layouts, setLayouts] = useState<LayoutSuggestion | null>(null)
  // A request read by one account is not shown to the next one (browser check, 6 Dec).
  const { me } = useSession()
  const canDraft = me?.role === 'ENGINEER' // the API allows drafting to ENGINEER only
  const [promptOwner, setPromptOwner] = useState<string | null>(null)
  if ((me?.user_id ?? null) !== promptOwner) {
    setPromptOwner(me?.user_id ?? null)
    setPrompt(null)
    setLayouts(null)
  }
  // A draft is linked to the request only while the form still says what the request named.
  const linked =
    prompt !== null &&
    prompt.used_revision_id === null &&
    prompt.candidates.includes(variantId) &&
    (changeId.trim() || null) === prompt.change_id

  const onRead = (p: LabelPrompt) => {
    setPrompt(p)
    if (p.decision === 'RESOLVED' && p.variant_id) {
      setVariantId(p.variant_id)
      setChangeId(p.change_id ?? '')
    }
  }

  useEffect(() => {
    fetchVariants().then(setVariants).catch((e: unknown) => setError(String(e)))
    const rev = hashParam('rev')
    if (rev) fetchLabel(rev).then(detail => {
      setLabel(detail)
      setVariantId(detail.variant_id)
      setChangeId(detail.change_request_id ?? '')
    }).catch((e: unknown) => setError(String(e)))
  }, [])

  const draft = (chosen?: { suggestion: LayoutSuggestion; option: number }) => {
    setBusy(true)
    setError(null)
    draftLabel(
      variantId,
      changeId.trim() || null,
      linked && prompt ? prompt.id : null,
      chosen ? { suggestionId: chosen.suggestion.id, option: chosen.option } : null,
    )
      .then((d) => {
        if (chosen) setLayouts({ ...chosen.suggestion, used_option: chosen.option, used_revision_id: d.revision_id })
        if (linked && prompt) setPrompt({ ...prompt, used_revision_id: d.revision_id })
        return fetchLabel(d.revision_id)
      })
      .then((l) => {
        setLabel(l)
        window.location.hash = `studio?rev=${l.revision_id}`
        // The layout cards are tall: bring the new draft into view once it is on the page.
        if (chosen) window.setTimeout(() => drafted.current?.scrollIntoView({ behavior: 'smooth' }), 50)
      })
      .catch((e: unknown) => setError(String(e)))
      .finally(() => setBusy(false))
  }

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Label Studio</h2>
        <p className="text-sm text-slate-600">
          Drafts are built only from approved facts, the phrase library and symbol references, then rendered to a real PDF with a GS1 DataMatrix.
        </p>
      </div>
      <LabelPromptPanel
        prompt={prompt}
        onRead={onRead}
        onPick={(v, c) => {
          setVariantId(v)
          setChangeId(c ?? '')
        }}
        linked={linked}
      />
      <div className="flex flex-wrap items-end gap-2 rounded-md border border-slate-200 bg-white p-4 text-sm">
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">Variant</span>
          <select aria-label="Variant" value={variantId} onChange={(e) => setVariantId(e.target.value)} className="rounded border border-slate-300 px-2 py-1 font-mono">
            {variants.length === 0 && <option value={variantId}>{variantId}</option>}
            {variants.map((v) => (
              <option key={v.variant_id} value={v.variant_id}>{v.variant_id}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col">
          <span className="text-xs text-slate-500">After change (optional)</span>
          <input value={changeId} onChange={(e) => setChangeId(e.target.value)} placeholder="current approved state" className="w-64 rounded border border-slate-300 px-2 py-1 font-mono" />
        </label>
        <button
          type="button"
          disabled={busy || !canDraft}
          onClick={() => draft()}
          title={canDraft ? undefined : 'Only an engineer drafts labels'}
          className="rounded bg-slate-900 px-3 py-1.5 font-medium text-white disabled:opacity-50"
        >
          {busy ? 'Rendering…' : 'Draft label'}
        </button>
      </div>
      {!canDraft && <p className="text-xs text-slate-500">Only an engineer can draft a label. You can open and read existing drafts.</p>}
      <LayoutPanel
        variantId={variantId}
        changeId={changeId.trim() || null}
        canDraft={canDraft}
        busy={busy}
        suggestion={layouts}
        onSuggestion={setLayouts}
        onUse={(suggestion, option) => draft({ suggestion, option })}
      />
      {error && <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      {label && (
        <div ref={drafted} className="grid gap-4 lg:grid-cols-5">
          <div className="space-y-2 lg:col-span-3">
            <div className="flex items-center justify-between text-sm">
              <span className="font-mono text-xs text-slate-500">{label.revision_id} · {label.variant_id} · {label.status}</span>
              {label.artifact_hash && (
                <span className="space-x-3">
                  <button type="button" onClick={() => setShowRedline((x) => !x)} className="text-slate-700 underline">
                    {showRedline ? 'Show artwork' : 'Show redline'}
                  </button>
                  <a href={artworkUrl(label.revision_id, 'pdf')} target="_blank" rel="noreferrer" className="text-slate-700 underline">PDF</a>
                  <a href={`#validation?rev=${label.revision_id}`} className="font-medium text-slate-900 underline">Verify →</a>
                </span>
              )}
            </div>
            {label.artifact_hash ? (
              <img
                src={showRedline ? redlineUrl(label.revision_id) : artworkUrl(label.revision_id)}
                alt={showRedline ? 'Redline against the approved label' : 'Rendered label artwork'}
                className="w-full rounded border border-slate-300 bg-white"
              />
            ) : (
              <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800">
                Layout blocked: {label.blocked_reason}
              </div>
            )}
            {showRedline && <p className="text-xs text-slate-500">Green = new element; orange = changed value; removed elements are listed at the top.</p>}
          </div>
          <div className="space-y-2 text-sm lg:col-span-2">
            <div className="rounded-md border border-slate-200 bg-white p-3">
              <div className="mb-2 text-xs font-semibold tracking-wide text-slate-500">ELEMENTS ON THIS DRAFT</div>
              <ul className="space-y-1.5">
                {label.elements.map((e) => (
                  <li key={e.key}>
                    <span className="font-mono text-xs">{e.key}</span>
                    <div className="text-xs text-slate-600">
                      {fmt(e.value)}
                      {e.justified_by.length > 0 && <> · ← {e.justified_by.join(', ')}</>}
                      {e.exception && <> · not rule-required ({e.exception})</>}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-md border border-slate-200 bg-white p-3 font-mono text-[11px] text-slate-500">
              font {label.font_size} pt · {label.renderer_version}
              <br />layout {label.layout ? 'chosen by a person from the suggestions' : 'standard'}
              <br />artifact {label.artifact_hash?.slice(0, 23)}…
              <br />rules {label.ruleset_hash?.slice(0, 23)}…
              <br />phrases {label.phrase_hash?.slice(0, 23)}…
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
