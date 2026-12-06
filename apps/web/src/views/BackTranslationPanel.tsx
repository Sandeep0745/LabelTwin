// AI back-translation of one DE/FR phrase (FR-65, ADR-035). The model reads only the translated
// text; its English is compared with the reviewed English by fixed checks. Advisory: it never
// approves, blocks or changes anything.
import { useEffect, useState } from 'react'
import { backTranslate, fetchBackTranslations, type BackTranslation, type BackTranslationList } from '../api/translations'
import { useSession } from '../components/session-context'

const VERDICT_STYLE = {
  NO_DIFFERENCE_FOUND: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  REVIEW: 'bg-amber-100 text-amber-900 border-amber-300',
}
const VERDICT_TEXT = {
  NO_DIFFERENCE_FOUND: 'No difference found by the fixed checks (this does not prove the translation right)',
  REVIEW: 'Review: the back-translation differs from the English source',
}

function Result({ b }: { b: BackTranslation }) {
  return (
    <div className={`space-y-2 rounded border p-3 ${b.stale ? 'border-slate-200 opacity-70' : 'border-slate-300'}`}>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="font-mono">{b.id}</span>
        <span className={b.provider_kind === 'LIVE' ? 'text-violet-700' : 'text-amber-700'}>
          {b.provider_label}{b.model ? ` · ${b.model}` : ''}
        </span>
        <span className="text-slate-500">{new Date(b.created_at).toLocaleString()} · {b.created_by}</span>
        {b.stale && <span className="rounded bg-slate-200 px-1.5 py-0.5">STALE: the {b.language} text changed since</span>}
      </div>
      <div className="grid gap-2 md:grid-cols-3">
        <div>
          <p className="text-xs text-slate-500">{b.language} text ({b.source_status})</p>
          <p className="rounded bg-slate-50 p-2">{b.source_text}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Reviewed English</p>
          <p className="rounded bg-slate-50 p-2">{b.english_text}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Back-translation ({b.decision})</p>
          <p className="rounded bg-sky-50 p-2">{b.back_translation ?? '—'}</p>
        </div>
      </div>
      {b.findings.map((f, i) => (
        <p key={i} className={`text-xs ${f.severity === 'reject' ? 'text-red-700' : 'text-slate-600'}`}>
          <span className="font-mono">{f.code}</span>: {f.detail}
        </p>
      ))}
      {b.notes && <p className="text-xs text-slate-600">Notes ({b.provider_kind === 'FIXTURE' ? 'hand-written fixture' : 'AI'}): {b.notes}</p>}
      {b.comparison && (
        <>
          <p className={`rounded border px-2 py-1 text-xs ${VERDICT_STYLE[b.comparison.verdict]}`}>{VERDICT_TEXT[b.comparison.verdict]}</p>
          <p className="text-xs">
            <span className="text-slate-500">English vs back-translation: </span>
            {b.comparison.segments.map((s, i) => (
              <span key={i} className={s.op === 'removed' ? 'bg-red-100 line-through' : s.op === 'added' ? 'bg-emerald-100' : ''}>{s.text}</span>
            ))}
          </p>
          <ul className="list-disc pl-5 text-xs">
            {b.comparison.findings.map((f, i) => (
              <li key={i} className="text-amber-800">
                <span className="font-mono">{f.check_id}</span> [{f.item}] {f.message}
                {(f.expected !== null || f.actual !== null) && (
                  <span className="text-slate-500"> · expected {JSON.stringify(f.expected)} · found {JSON.stringify(f.actual)}</span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

export function BackTranslationPanel({ phrases }: { phrases: string[] }) {
  const { me } = useSession()
  const [phrase, setPhrase] = useState('SINGLE_USE')
  const [language, setLanguage] = useState('fr')
  const [list, setList] = useState<BackTranslationList>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const author = me?.role === 'ENGINEER' || me?.role === 'RA'

  useEffect(() => {
    if (!me) return
    fetchBackTranslations(phrase, language).then(setList).catch((e: unknown) => setError(String(e)))
  }, [me, phrase, language])

  async function run() {
    setBusy(true)
    setError('')
    try {
      await backTranslate(phrase, language)
      setList(await fetchBackTranslations(phrase, language))
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-3 rounded border border-slate-200 bg-white p-4 text-sm">
      <h3 className="font-semibold text-slate-900">4 · AI back-translation (FR-65, advisory)</h3>
      <p className="text-xs text-slate-500">
        The model reads only the {language} text, never the English, and translates it back. Fixed checks compare its English with
        the reviewed English: numbers, units, codes, glossary terms and negations. Engineers and RAs can run it; anyone signed in can read it.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1">
          Phrase
          <select className="rounded border px-2 py-1" value={phrase} onChange={(e) => setPhrase(e.target.value)}>
            {(phrases.length ? phrases : [phrase]).map((p) => <option key={p}>{p}</option>)}
          </select>
        </label>
        <label className="grid gap-1">
          Language
          <select className="rounded border px-2 py-1" value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="de">de</option>
            <option value="fr">fr</option>
          </select>
        </label>
        {author && (
          <button type="button" className="rounded bg-slate-900 px-3 py-1.5 text-white disabled:opacity-50" disabled={busy}
            onClick={() => void run()}>
            {busy ? 'Back-translating…' : 'Back-translate'}
          </button>
        )}
      </div>
      {error && <p className="rounded border border-red-300 bg-red-50 p-2 text-xs text-red-800">{error}</p>}
      {list && (
        <>
          <p className="text-xs text-amber-900">{list.notice}</p>
          {list.back_translations.length === 0 && <p className="text-xs text-slate-500">No back-translations for {phrase} {language} yet.</p>}
          {list.back_translations.map((b) => <Result key={b.id} b={b} />)}
        </>
      )}
    </div>
  )
}
