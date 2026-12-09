// AI back-translation of one DE/FR phrase (FR-65, ADR-035). The model reads only the translated
// text; its English is compared with the reviewed English by fixed checks. Advisory: it never
// approves, blocks or changes anything.
import { useEffect, useState } from 'react'
import { backTranslate, fetchBackTranslations, type BackTranslation, type BackTranslationList } from '../api/translations'
import { LANGUAGE } from '../components/label-state'
import { elementName } from '../components/scan-verdict'
import { useSession } from '../components/session-context'

const VERDICT_STYLE = {
  NO_DIFFERENCE_FOUND: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  REVIEW: 'bg-amber-100 text-amber-900 border-amber-300',
}
const VERDICT_TEXT = {
  NO_DIFFERENCE_FOUND: 'No difference found by the fixed checks (this does not prove the translation right)',
  REVIEW: 'Review: the back-translation differs from the English source',
}

function Step({ title, text, language, note }: { title: string; text: string | null; language: string; note: string }) {
  return (
    <div className="min-w-0 flex-1">
      <p className="text-xs text-slate-600">{title}</p>
      <p lang={language} className="mt-1 rounded-md bg-slate-50 px-4 py-3 text-base text-slate-900">{text ?? 'No answer'}</p>
      <p className="mt-1 text-xs text-slate-500">{note}</p>
    </div>
  )
}

function Result({ b }: { b: BackTranslation }) {
  const ai = b.provider_kind === 'LIVE' || b.provider_kind === 'RECORDED'
  const name = LANGUAGE[b.language] ?? b.language
  return (
    <div className={`rise space-y-3 border-t border-slate-200 pt-4 ${b.stale ? 'opacity-70' : ''}`}>
      <div className="flex flex-col gap-3 md:flex-row md:items-center">
        <Step title={`${name} label text`} text={b.source_text} language={b.language} note="The only text the model gets" />
        <span aria-hidden="true" className="text-center text-2xl text-violet-700 max-md:rotate-90">→</span>
        <Step title="Translated back" text={b.back_translation} language="en" note={`${b.provider_label}${b.model ? ` · ${b.model}` : ''}`} />
        <span aria-hidden="true" className="text-center text-2xl text-slate-500">=?</span>
        <Step title="Reviewed English" text={b.english_text} language="en" note="Compared by fixed rules" />
      </div>
      {b.comparison && (
        <div className={`rounded-md border px-4 py-3 ${VERDICT_STYLE[b.comparison.verdict]}`}>
          <p className="font-semibold">{VERDICT_TEXT[b.comparison.verdict]}</p>
          <p className="mt-1 text-sm">
            {b.comparison.segments.map((s, i) => (
              <span key={i} className={s.op === 'removed' ? 'bg-red-200 line-through' : s.op === 'added' ? 'bg-emerald-200' : ''}>{s.text}</span>
            ))}
          </p>
          {b.comparison.findings.map((f, i) => (
            <p key={i} title={f.check_id} className="mt-1 text-sm">
              {f.message}
              {(f.expected !== null || f.actual !== null) && <> Expected {JSON.stringify(f.expected)}, found {JSON.stringify(f.actual)}.</>}
            </p>
          ))}
        </div>
      )}
      {b.findings.map((f, i) => (
        <p key={i} className={`text-xs ${f.severity === 'reject' ? 'text-red-700' : 'text-slate-600'}`}><span className="font-mono">{f.code}</span>: {f.detail}</p>
      ))}
      <p className="text-xs text-slate-500">
        {b.notes && <>Note from the {ai ? 'AI' : 'hand-written example'}: {b.notes} · </>}
        {new Date(b.created_at).toLocaleString('en-GB')} by {b.created_by}
        {b.stale && <b className="text-amber-900"> · Old: the {name} text has changed since</b>}
      </p>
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
    <div className="space-y-3 rounded-lg border border-violet-200 bg-white p-5 text-sm">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h3 className="font-semibold text-slate-900">Let an AI translate it back</h3>
          <p className="mt-1 max-w-[65ch] text-xs text-slate-600">
            The AI never sees the English text. If its answer says something else, the translation may be wrong. A person decides.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3 text-xs text-slate-600">
          <label className="grid gap-1">
            Phrase
            <select className="rounded border px-2 py-1.5 text-sm" value={phrase} onChange={(e) => setPhrase(e.target.value)}>
              {(phrases.length ? phrases : [phrase]).map((p) => <option key={p} value={p}>{elementName(p)}</option>)}
            </select>
          </label>
          <label className="grid gap-1">
            Language
            <select className="rounded border px-2 py-1.5 text-sm" value={language} onChange={(e) => setLanguage(e.target.value)}>
              <option value="de">German</option>
              <option value="fr">French</option>
            </select>
          </label>
          {author ? (
            <button type="button" className="rounded-md bg-violet-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={busy} onClick={() => void run()}>
              {busy ? 'Translating back…' : 'Back-translate'}
            </button>
          ) : <span className="py-2">Engineers and RAs can run it.</span>}
        </div>
      </div>
      {error && <p className="rounded border border-red-300 bg-red-50 p-2 text-xs text-red-800">{error}</p>}
      {list && (
        <>
          {list.back_translations.length === 0 && <p className="text-sm text-slate-600">Not tried yet for this phrase in {LANGUAGE[language] ?? language}.</p>}
          {list.back_translations.slice(0, 1).map((b) => <Result key={b.id} b={b} />)}
          {list.back_translations.length > 1 && (
            <details className="text-xs text-slate-600">
              <summary className="cursor-pointer">Earlier runs ({list.back_translations.length - 1})</summary>
              {list.back_translations.slice(1).map((b) => <Result key={b.id} b={b} />)}
            </details>
          )}
          <p className="text-xs text-slate-600">{list.notice}</p>
        </>
      )}
    </div>
  )
}
