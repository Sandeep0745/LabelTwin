// Translation check of EN/DE/FR label text (FR-47, ADR-031; case study approach #6).
// Consistency, not meaning: terms, numbers, units, codes, coverage and approval across languages.
// Read-only: it never approves a translation or changes the phrase library. Section 4 adds the
// advisory AI back-translation (FR-65, ADR-035).
import { useEffect, useMemo, useState } from 'react'
import { fetchVariants, type Variant } from '../api/labels'
import {
  checkCandidate,
  fetchLabelSetCheck,
  fetchLibraryCheck,
  type CandidateReport,
  type LabelSetReport,
  type LibraryReport,
  type TranslationFinding,
} from '../api/translations'
import { useSession } from '../components/session-context'
import { BackTranslationPanel } from './BackTranslationPanel'

type Verdict = LibraryReport['verdict']
const VERDICT_STYLE: Record<Verdict, string> = {
  BLOCKED: 'bg-red-100 text-red-800 border-red-300',
  REVIEW_REQUIRED: 'bg-amber-100 text-amber-900 border-amber-300',
  SELECTED_CHECKS_PASSED: 'bg-emerald-100 text-emerald-800 border-emerald-300',
}
const VERDICT_TEXT: Record<Verdict, string> = {
  BLOCKED: 'Blocked: a translation is missing, unapproved or inconsistent',
  REVIEW_REQUIRED: 'Review required: terminology or untranslated text to confirm',
  SELECTED_CHECKS_PASSED: 'Selected checks passed (consistency only, not a translation approval)',
}
const SEVERITY_STYLE: Record<TranslationFinding['severity'], string> = {
  blocking: 'text-red-700',
  review: 'text-amber-700',
  info: 'text-slate-500',
}
const STATUS_STYLE: Record<string, string> = {
  APPROVED_FOR_DEMO: 'text-emerald-700',
  NOT_TRANSLATED: 'text-slate-400',
  MISSING: 'text-red-700 font-semibold',
}

const show = (v: unknown): string =>
  v === null || v === undefined ? '' : typeof v === 'string' ? v : JSON.stringify(v)

function Verdict({ verdict, counts }: { verdict: Verdict; counts: Record<string, number> }) {
  return (
    <div className={`rounded border p-3 text-sm ${VERDICT_STYLE[verdict]}`}>
      <p className="font-semibold">{VERDICT_TEXT[verdict]}</p>
      <p>{counts.blocking} blocking · {counts.review} review · {counts.info} info</p>
    </div>
  )
}

function Findings({ findings }: { findings: TranslationFinding[] }) {
  return (
    <ul className="space-y-1 text-sm">
      {findings.length === 0 && <li className="text-slate-500">No findings.</li>}
      {findings.map((f, i) => (
        <li key={`${f.check_id}-${f.item}-${f.language ?? ''}-${i}`}>
          <span className={`font-mono text-xs ${SEVERITY_STYLE[f.severity]}`}>{f.severity.toUpperCase()} {f.check_id}</span>{' '}
          <span className="font-mono text-xs">[{f.item}{f.language ? ` · ${f.language}` : ''}]</span> {f.message}
          {(f.expected !== null || f.actual !== null) && (
            <span className="text-xs text-slate-500"> · expected {show(f.expected) || '—'} · found {show(f.actual) || '—'}</span>
          )}
        </li>
      ))}
    </ul>
  )
}

export function TranslationCheck() {
  const { me } = useSession()
  const [variants, setVariants] = useState<Variant[]>([])
  const [library, setLibrary] = useState<LibraryReport>()
  const [sku, setSku] = useState('CVC-7020-20-1L')
  const [market, setMarket] = useState('EU')
  const [changeId, setChangeId] = useState('')
  const [labelSet, setLabelSet] = useState<LabelSetReport>()
  const [phrase, setPhrase] = useState('STERILE_EO')
  const [language, setLanguage] = useState('de')
  const [text, setText] = useState('')
  const [candidate, setCandidate] = useState<CandidateReport>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    fetchVariants().then(setVariants).catch((e: unknown) => setError(String(e)))
  }, [])
  useEffect(() => {
    if (!me) return
    fetchLibraryCheck().then(setLibrary).catch((e: unknown) => setError(String(e)))
  }, [me])

  const skus = useMemo(() => [...new Set(variants.map((v) => v.sku))].sort(), [variants])
  const phrases = library ? Object.keys(library.matrix) : []

  async function act(work: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await work()
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  const flagged = new Set(labelSet?.findings.map((f) => `${f.item}|${f.language ?? ''}`))

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Translation Check</h2>
        <p className="text-sm text-slate-500">
          For: anyone signed in · FR-47 · rule-based, advisory. Checks EN/DE/FR label text for consistency:
          the same numbers, units and codes, the glossary's terms, every element in every language, translations
          present and approved. It does not judge meaning.
        </p>
      </div>
      {!me && <p className="text-sm text-amber-700">Sign in to run the checks.</p>}
      {error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {/* 1. One SKU in every language */}
      <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
        <h3 className="font-semibold text-slate-900">1 · One label in every language</h3>
        <fieldset disabled={!me || busy} className="flex flex-wrap items-end gap-3">
          <label className="grid gap-1">
            SKU
            <select className="rounded border px-2 py-1" value={sku} onChange={(e) => { setSku(e.target.value); setLabelSet(undefined) }}>
              {(skus.length ? skus : [sku]).map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
          <label className="grid gap-1">
            Market
            <select className="rounded border px-2 py-1" value={market} onChange={(e) => { setMarket(e.target.value); setLabelSet(undefined) }}>
              <option value="EU">EU (en, de, fr)</option>
              <option value="US">US (en)</option>
            </select>
          </label>
          <label className="grid gap-1">
            After a change (optional)
            <input className="rounded border px-2 py-1" value={changeId} placeholder="chg-…" onChange={(e) => { setChangeId(e.target.value); setLabelSet(undefined) }} />
          </label>
          <button type="button" className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50"
            onClick={() => void act(async () => setLabelSet(await fetchLabelSetCheck(sku, market, changeId.trim() || undefined)))}>
            {busy ? 'Checking…' : 'Check label set'}
          </button>
        </fieldset>
        {labelSet && (
          <div className="space-y-3">
            <Verdict verdict={labelSet.verdict} counts={labelSet.counts} />
            <p className="text-xs text-slate-500">
              Unit labels of {labelSet.sku} for {labelSet.market}, as required {labelSet.change_id ? `after change ${labelSet.change_id}` : 'today'} ({labelSet.requirements_as_of}). Highlighted cells have a finding.
            </p>
            <div className="min-w-0 overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b text-slate-500">
                    <th className="py-1 pr-2">Element</th>
                    {labelSet.languages.map((l) => <th key={l} className="py-1 pr-2 uppercase">{l}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {labelSet.rows.map((r) => (
                    <tr key={r.element_key} className="border-b align-top">
                      <td className="py-1 pr-2 font-mono text-xs">{r.element_key}</td>
                      {labelSet.languages.map((l) => (
                        <td key={l} className={`py-1 pr-2 [overflow-wrap:anywhere] ${flagged.has(`${r.element_key}|${l}`) ? 'bg-amber-50 outline outline-1 outline-amber-300' : ''}`}>
                          {r.texts[l] ?? <span className="text-red-700">missing</span>}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Findings findings={labelSet.findings} />
          </div>
        )}
      </div>

      {/* 2. A proposed translation */}
      <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
        <h3 className="font-semibold text-slate-900">2 · Check a proposed translation before approval</h3>
        <fieldset disabled={!me || busy} className="grid gap-3">
          <div className="flex flex-wrap gap-3">
            <label className="grid gap-1">
              Phrase
              <select className="rounded border px-2 py-1" value={phrase} onChange={(e) => { setPhrase(e.target.value); setCandidate(undefined) }}>
                {(phrases.length ? phrases : [phrase]).map((p) => <option key={p}>{p}</option>)}
              </select>
            </label>
            <label className="grid gap-1">
              Language
              <select className="rounded border px-2 py-1" value={language} onChange={(e) => { setLanguage(e.target.value); setCandidate(undefined) }}>
                <option value="de">de</option>
                <option value="fr">fr</option>
              </select>
            </label>
          </div>
          <label className="grid gap-1">
            Proposed text
            <textarea className="rounded border px-2 py-1" rows={2} maxLength={2000} value={text} onChange={(e) => { setText(e.target.value); setCandidate(undefined) }} />
          </label>
          <div>
            <button type="button" className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50" disabled={!text.trim()}
              onClick={() => void act(async () => setCandidate(await checkCandidate(phrase, language, text)))}>
              Check translation
            </button>
          </div>
        </fieldset>
        {candidate && (
          <div className="space-y-2">
            <Verdict verdict={candidate.verdict} counts={candidate.counts} />
            <p className="text-xs text-slate-600">
              English source: “{candidate.source_text}” · current {candidate.language}:{' '}
              {candidate.current_text ? `“${candidate.current_text}” (${candidate.current_status})` : 'none'}. The library is not changed:
              a new wording still enters as a draft and needs a human approval.
            </p>
            <Findings findings={candidate.findings} />
          </div>
        )}
      </div>

      {/* 3. Library coverage and glossary */}
      {library && (
        <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
          <h3 className="font-semibold text-slate-900">3 · Phrase library coverage</h3>
          <Verdict verdict={library.verdict} counts={library.counts} />
          <p className="text-xs text-slate-500">
            Which languages each phrase needs comes from planning all {library.variants_planned} label variants as drafting does.
          </p>
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b text-slate-500">
                <th className="py-1 pr-2">Phrase</th>
                {library.languages.map((l) => <th key={l} className="py-1 pr-2 uppercase">{l}</th>)}
              </tr>
            </thead>
            <tbody>
              {Object.entries(library.matrix).map(([key, row]) => (
                <tr key={key} className="border-b">
                  <td className="py-1 pr-2 font-mono text-xs">{key}</td>
                  {library.languages.map((l) => (
                    <td key={l} className={`py-1 pr-2 text-xs ${STATUS_STYLE[row[l] ?? ''] ?? 'text-amber-700'}`}>
                      {row[l] ?? '—'}{(library.needed[key] ?? []).includes(l) ? ' · needed' : ''}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <Findings findings={library.findings} />
          <details className="text-xs text-slate-600">
            <summary className="cursor-pointer">Glossary ({library.glossary.terms.length} terms, {library.glossary.reviewer_kind}: {library.glossary.written_by})</summary>
            <table className="mt-2 w-full border-collapse text-left">
              <thead>
                <tr className="border-b text-slate-500"><th className="py-1 pr-2">Term</th><th className="py-1 pr-2">EN</th><th className="py-1 pr-2">DE</th><th className="py-1 pr-2">FR</th><th className="py-1">Avoid</th></tr>
              </thead>
              <tbody>
                {library.glossary.terms.map((t) => (
                  <tr key={t.key} className="border-b">
                    <td className="py-1 pr-2 font-mono">{t.key}</td>
                    <td className="py-1 pr-2">{t.en.join(', ')}</td>
                    <td className="py-1 pr-2">{(t.de ?? []).join(', ')}</td>
                    <td className="py-1 pr-2">{(t.fr ?? []).join(', ')}</td>
                    <td className="py-1">{Object.entries(t.avoid).map(([l, f]) => `${l}: ${f.join(', ')}`).join('; ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-1">Same in every language: {library.glossary.invariant.join(', ')}</p>
          </details>
          <p className="text-xs text-slate-500">{library.notice}</p>
        </div>
      )}

      {/* 4. AI back-translation (FR-65) */}
      {me && <BackTranslationPanel phrases={phrases} />}
    </section>
  )
}
