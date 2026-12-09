// Translation check of EN/DE/FR label text (FR-47, ADR-031; case study approach #6).
// Consistency, not meaning: terms, numbers, units, codes, coverage and approval across languages.
// Read-only: it never approves a translation or changes the phrase library. The last part is the
// advisory AI back-translation (FR-65, ADR-035).
import { useEffect, useMemo, useState } from 'react'
import { fetchVariants, type Variant } from '../api/labels'
import {
  checkCandidate, fetchLabelSetCheck, fetchLibraryCheck,
  type CandidateReport, type LabelSetReport, type LibraryReport, type TranslationFinding,
} from '../api/translations'
import { GlossaryText } from '../components/GlossaryText'
import { LANGUAGE } from '../components/label-state'
import { elementName } from '../components/scan-verdict'
import { useSession } from '../components/session-context'
import { BackTranslationPanel } from './BackTranslationPanel'

type Verdict = LibraryReport['verdict']
const VERDICT: Record<Verdict, { title: string; box: string }> = {
  BLOCKED: { title: 'Blocked', box: 'border-red-400 bg-red-50' },
  REVIEW_REQUIRED: { title: 'A person must look at this', box: 'border-amber-400 bg-amber-50' },
  SELECTED_CHECKS_PASSED: { title: 'Selected checks passed', box: 'border-emerald-400 bg-emerald-50' },
}
const DOT: Record<TranslationFinding['severity'], string> = { blocking: 'bg-st-blocked', review: 'bg-st-waiting', info: 'bg-slate-400' }
const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
// Texts to try. They go through the same check as your own text.
const TRIES = [
  { title: 'Correct', text: 'Steril. Sterilisiert mit Ethylenoxid.' },
  { title: 'Old spelling', text: 'Steril. Sterilisiert mit Äthylenoxid.' },
  { title: 'Method forgotten', text: 'Steril. Sterilisiert.' },
  { title: 'Not translated', text: 'Sterile. Sterilized using ethylene oxide.' },
]

const show = (v: unknown): string =>
  v === null || v === undefined ? '' : typeof v === 'string' ? v : Array.isArray(v) ? v.join(' or ') : JSON.stringify(v)

function Result({ verdict, findings }: { verdict: Verdict; findings: TranslationFinding[] }) {
  return (
    <div role="status" className={`rise rounded-lg border-l-4 px-5 py-4 ${VERDICT[verdict].box}`}>
      <p className="text-lg font-semibold text-slate-900">{VERDICT[verdict].title}</p>
      {findings.length === 0 && <p className="text-sm text-slate-700">Terms, numbers, units and codes agree. This does not approve a translation.</p>}
      <ul className="mt-1 space-y-2 text-sm">
        {findings.map((f, i) => (
          <li key={`${f.check_id}-${f.item}-${f.language ?? ''}-${i}`} title={f.check_id} className="flex gap-2.5">
            <span aria-hidden="true" className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${DOT[f.severity]}`} />
            <span className="text-slate-800">
              <b className="text-slate-900">{elementName(f.item)}{f.language ? `, ${LANGUAGE[f.language] ?? f.language}` : ''}:</b> {f.message}
              {(show(f.expected) || show(f.actual)) && <span className="text-slate-600"> Expected: {show(f.expected) || 'nothing'}; found: {show(f.actual) || 'nothing'}</span>}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Coverage({ library }: { library: LibraryReport }) {
  return (
    <div className="overflow-x-auto">
      <div className="grid min-w-[22rem] items-center gap-1 text-sm" style={{ gridTemplateColumns: `minmax(9rem, 1fr) repeat(${library.languages.length}, 5.5rem)` }}>
        <span />
        {library.languages.map((l) => <span key={l} className="text-center text-xs text-slate-600">{LANGUAGE[l] ?? l}</span>)}
        {Object.entries(library.matrix).map(([key, row]) => [
          <span key={key} className="truncate pr-2 text-slate-800" title={key}>{elementName(key)}</span>,
          ...library.languages.map((l, i) => {
            const status = row[l]
            const ok = status === 'APPROVED_FOR_DEMO'
            const needed = (library.needed[key] ?? []).includes(l)
            const none = status === 'NOT_TRANSLATED' || status === 'MISSING' || status === undefined
            const text = ok ? 'Approved' : none ? (needed ? 'Missing' : 'Not needed') : 'Draft'
            const look = ok ? 'bg-st-released font-semibold text-rail'
              : !none ? 'bg-st-waiting font-semibold text-rail'
              : needed ? 'bg-st-blocked font-semibold text-rail' : 'bg-slate-50 text-slate-500'
            return (
              <span key={key + l} title={status} className={`cell-in flex h-7 items-center justify-center rounded-sm text-xs ${look}`} style={{ animationDelay: `${i * 60}ms` }}>
                {text}
              </span>
            )
          }),
        ])}
      </div>
    </div>
  )
}

export function TranslationCheck() {
  const { me } = useSession()
  const signedIn = me !== null
  const [variants, setVariants] = useState<Variant[]>([])
  const [library, setLibrary] = useState<LibraryReport | null>(null)
  const [sku, setSku] = useState('CVC-7020-20-1L')
  const [changeId, setChangeId] = useState('')
  const [asked, setAsked] = useState('') // the change number that was submitted
  const [labelSet, setLabelSet] = useState<LabelSetReport | null>(null)
  const [lit, setLit] = useState<string | null>(null)
  const [phrase, setPhrase] = useState('STERILE_EO')
  const [language, setLanguage] = useState('de')
  const [text, setText] = useState('')
  const [candidate, setCandidate] = useState<CandidateReport | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    fetchVariants().then(setVariants).catch((e: unknown) => setError(String(e)))
  }, [])
  useEffect(() => {
    if (signedIn) fetchLibraryCheck().then(setLibrary).catch((e: unknown) => setError(String(e)))
  }, [signedIn])
  // Read-only, so the label on screen is checked without a click.
  useEffect(() => {
    if (!signedIn) return
    let active = true
    fetchLabelSetCheck(sku, 'EU', asked || undefined)
      .then((r) => { if (active) setLabelSet(r) })
      .catch((e: unknown) => { if (active) setError(String(e).replace('Error: ', '')) })
    return () => { active = false }
  }, [signedIn, sku, asked])

  const skus = useMemo(() => [...new Set(variants.map((v) => v.sku))].sort(), [variants])
  const phrases = library ? Object.keys(library.matrix) : []
  const withEnglish = phrases.filter((p) => library?.matrix[p]?.en === 'APPROVED_FOR_DEMO')
  const flagged = new Set(labelSet?.findings.map((f) => `${f.item}|${f.language ?? ''}`))
  const rows = labelSet?.rows.filter((r) => Object.values(r.texts).some((t) => t !== '')) ?? []

  const check = (t: string) => {
    if (busy || !t.trim()) return
    setText(t)
    setBusy(true)
    setError('')
    checkCandidate(phrase, language, t)
      .then(setCandidate)
      .catch((e: unknown) => setError(String(e).replace('Error: ', '')))
      .finally(() => setBusy(false))
  }

  return (
    <section className="space-y-6">
      <div>
        <h2>Translation Check</h2>
        <p className="mt-1 text-sm text-slate-600">
          Does the label say the same in every language? Fixed rules compare terms, numbers, units and codes, and check that every translation is there and approved. They do not judge meaning.
        </p>
      </div>
      {!signedIn && <p className="text-sm text-amber-700">Sign in to run the checks.</p>}
      {error && <p role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {signedIn && (
        <div className={PANEL}>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h3 className="font-semibold text-slate-900">One pouch label in three languages</h3>
              <p className="text-xs text-slate-600">Point at a dotted word to see the same term in the other languages.</p>
            </div>
            <form
              className="flex flex-wrap items-end gap-3 text-xs text-slate-600"
              onSubmit={(e) => {
                e.preventDefault()
                if (changeId.trim() === asked) return
                setError('')
                setLabelSet(null)
                setAsked(changeId.trim())
              }}
            >
              <details>
                <summary className="cursor-pointer py-2">After a change</summary>
                <span className="flex gap-2">
                  <input aria-label="Change number" className="w-48 rounded border px-2 py-1.5 text-sm" value={changeId} placeholder="chg-…" onChange={(e) => setChangeId(e.target.value)} />
                  <button type="submit" className="rounded border border-slate-400 px-3">Check</button>
                </span>
              </details>
              <label className="grid gap-1">
                Product
                <select className="rounded border px-2 py-1.5 text-sm" value={sku} onChange={(e) => { setError(''); setLabelSet(null); setSku(e.target.value) }}>
                  {(skus.length ? skus : [sku]).map((s) => <option key={s}>{s}</option>)}
                </select>
              </label>
            </form>
          </div>
          {!labelSet && !error && <p className="mt-4 text-sm text-slate-600">Checking the three labels…</p>}
          {labelSet && (
            <div className="mt-4 space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[46rem] table-fixed border-collapse text-left text-sm">
                  <thead>
                    <tr>
                      <th className="w-40" />
                      {labelSet.languages.map((l) => <th key={l} className="px-3 pb-2 text-lg font-semibold text-slate-900">{LANGUAGE[l] ?? l}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, row) => (
                      <tr key={r.element_key} className="border-t align-top">
                        <th scope="row" className="py-3 pr-2 text-xs font-normal text-slate-600">{elementName(r.element_key)}</th>
                        {labelSet.languages.map((l) => {
                          const t = r.texts[l]
                          const bad = flagged.has(`${r.element_key}|${l}`)
                          return (
                            <td key={l} className={`rise px-3 py-3 [overflow-wrap:anywhere] text-slate-900 ${bad ? 'bg-amber-100' : ''}`} style={{ animationDelay: `${row * 40}ms` }}>
                              {t ? <GlossaryText text={t} language={l} terms={labelSet.glossary.terms} lit={lit} onLight={setLit} /> : <span className="text-red-700">missing</span>}
                              {bad && <span className="mt-1 block text-xs text-amber-900">Look at this, see below</span>}
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Result verdict={labelSet.verdict} findings={labelSet.findings} />
              <p className="text-xs text-slate-500">
                {labelSet.sku}, pouch, EU, as required {labelSet.change_id ? `after change ${labelSet.change_id}` : 'today'} ({labelSet.requirements_as_of}). Symbols without words are the same in every language and are not listed.
              </p>
            </div>
          )}
        </div>
      )}

      {signedIn && (
        <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
          <div className={PANEL}>
            <h3 className="font-semibold text-slate-900">Try a translation before anyone approves it</h3>
            <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600">
              <label className="grid gap-1">
                Phrase
                <select className="rounded border px-2 py-1.5 text-sm" value={phrase} onChange={(e) => { setPhrase(e.target.value); setCandidate(null); setText('') }}>
                  {(withEnglish.length ? withEnglish : [phrase]).map((p) => <option key={p} value={p}>{elementName(p)}</option>)}
                </select>
              </label>
              <label className="grid gap-1">
                Language
                <select className="rounded border px-2 py-1.5 text-sm" value={language} onChange={(e) => { setLanguage(e.target.value); setCandidate(null); setText('') }}>
                  <option value="de">German</option>
                  <option value="fr">French</option>
                </select>
              </label>
            </div>
            <form onSubmit={(e) => { e.preventDefault(); check(text) }}>
              <textarea aria-label="Proposed text" className="mt-3 w-full rounded border px-3 py-2 text-base" rows={2} maxLength={2000} value={text} placeholder="Type the proposed translation" onChange={(e) => { setText(e.target.value); setCandidate(null) }} />
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <button type="submit" disabled={!text.trim() || busy} className="rounded-md bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? 'Checking…' : 'Check translation'}</button>
                {phrase === 'STERILE_EO' && language === 'de' && (
                  <>
                    <span className="ml-2 text-xs text-slate-600">Or try:</span>
                    {TRIES.map((t) => (
                      <button key={t.title} type="button" disabled={busy} onClick={() => check(t.text)} className="rounded-full border border-slate-300 px-3 py-1 text-xs hover:border-accent hover:text-accent">{t.title}</button>
                    ))}
                  </>
                )}
              </div>
            </form>
            {candidate && (
              <div className="mt-4 space-y-3">
                <Result key={candidate.text} verdict={candidate.verdict} findings={candidate.findings} />
                <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-1 text-sm">
                  <dt className="text-slate-600">English</dt><dd>{candidate.source_text}</dd>
                  <dt className="text-slate-600">In use now</dt><dd>{candidate.current_text ?? 'nothing yet'}</dd>
                </dl>
                <p className="text-xs text-slate-600">Nothing is saved. A new wording still enters as a draft and needs a person’s approval.</p>
              </div>
            )}
          </div>

          {library && (
            <div className={PANEL}>
              <h3 className="font-semibold text-slate-900">Approved wording, phrase by phrase</h3>
              <p className="mt-1 mb-3 text-xs text-slate-600">“Not needed” means none of the {library.variants_planned} labels prints it in that language today.</p>
              <Coverage library={library} />
              {library.findings.length > 0 && <div className="mt-4"><Result verdict={library.verdict} findings={library.findings} /></div>}
              <details className="mt-4 text-xs text-slate-600">
                <summary className="cursor-pointer">Glossary: {library.glossary.terms.length} terms, written by {library.glossary.written_by}, review: {library.glossary.reviewer_kind.replace('_', ' ')}</summary>
                <div className="overflow-x-auto">
                  <table className="mt-2 w-full border-collapse text-left">
                    <thead><tr className="text-slate-500"><th className="py-1 pr-2">English</th><th className="py-1 pr-2">German</th><th className="py-1 pr-2">French</th><th className="py-1">Avoid</th></tr></thead>
                    <tbody>
                      {library.glossary.terms.map((t) => (
                        <tr key={t.key} className="border-t">
                          <td className="py-1 pr-2">{t.en.join(', ')}</td>
                          <td className="py-1 pr-2">{(t.de ?? []).join(', ')}</td>
                          <td className="py-1 pr-2">{(t.fr ?? []).join(', ')}</td>
                          <td className="py-1">{Object.values(t.avoid).flat().join(', ')}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-1">The same in every language: {library.glossary.invariant.join(', ')}</p>
              </details>
            </div>
          )}
          {!library && <p className={`${PANEL} text-sm text-slate-600`}>Checking the approved wording of every phrase…</p>}
        </div>
      )}

      {signedIn && <BackTranslationPanel phrases={phrases.filter((p) => ['de', 'fr'].some((l) => library?.matrix[p]?.[l] === 'APPROVED_FOR_DEMO'))} />}
      {library && <p className="max-w-[90ch] text-xs text-slate-600">{library.notice}</p>}
    </section>
  )
}
