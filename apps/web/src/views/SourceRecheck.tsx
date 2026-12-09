// The result of comparing the law text our rules use with another saved version (FR-48, ADR-032):
// the changed words, the rules citing them and the labels those rules shape. Advisory: changes nothing.
import type { ClauseChange, RecheckReport } from '../api/sources'
import { intoView } from '../components/into-view'
import { sourceName } from '../components/source-text'

type Verdict = RecheckReport['verdict']
const VERDICT: Record<Verdict, { title: string; box: string }> = {
  CANNOT_COMPARE: { title: 'Cannot compare: a saved text is damaged or belongs to another document', box: 'border-red-400 bg-red-50' },
  REVIEW_REQUIRED: { title: 'A clause our rules cite has changed', box: 'border-amber-400 bg-amber-50' },
  NO_CITED_CHANGE: { title: 'Nothing changed in the clauses our rules cite', box: 'border-emerald-400 bg-emerald-50' },
}
const STATUS: Record<ClauseChange['status'], string> = {
  UNCHANGED: 'unchanged', FORMAT_ONLY: 'only the format changed', CHANGED: 'changed', ADDED: 'new', REMOVED: 'removed',
}

// Long unchanged runs are shortened to their ends so the change stays in view; cuts fall between words.
function shorten(text: string, keep = 160): string {
  if (text.length <= keep * 2 + 20) return text
  const head = text.slice(0, keep)
  const tail = text.slice(-keep)
  const headCut = head.lastIndexOf(' ')
  const tailCut = tail.indexOf(' ')
  return `${headCut > 0 ? head.slice(0, headCut) : head} … ${tailCut >= 0 ? tail.slice(tailCut + 1) : tail}`
}

function Clause({ change }: { change: ClauseChange }) {
  return (
    <article className="rounded-sm bg-paper px-7 py-6 text-[#1b2a30] shadow-2xl shadow-black/50">
      <h4 className="flex flex-wrap items-baseline gap-x-3 font-semibold">
        {change.clause} <span className="text-xs font-normal text-[#52656d]">{STATUS[change.status]}</span>
      </h4>
      <p className="mt-2 max-h-[26rem] overflow-y-auto font-serif text-[15px] leading-relaxed whitespace-pre-wrap">
        {change.segments.map((s, i) =>
          s.op === 'same' ? <span key={i}>{shorten(s.text)}</span>
          : s.op === 'added' ? <ins key={i} className="rounded-sm bg-[#bff0da] px-0.5 text-[#0b3d2c] no-underline">{s.text}</ins>
          : <del key={i} className="rounded-sm bg-[#ffd5d8] px-0.5 text-[#7a1220]">{s.text}</del>,
        )}
      </p>
    </article>
  )
}

export function RecheckResult({ report }: { report: RecheckReport }) {
  const changed = report.changes.filter((c) => c.status !== 'UNCHANGED')
  const v = VERDICT[report.verdict]
  const simulated = report.compared.provenance === 'SIMULATED'
  return (
    <div ref={intoView} className="rise scroll-mt-20 space-y-5">
      <div role="status" className={`flex flex-wrap items-center gap-x-8 gap-y-3 rounded-lg border-l-4 px-5 py-4 ${v.box}`}>
        <div className="mr-auto">
          <h3 className="text-xl font-semibold text-slate-900">{v.title}</h3>
          <p className="text-sm text-slate-700">{sourceName(report.source, report.cited.title)}, {report.changes.length} saved {report.changes.length === 1 ? 'clause' : 'clauses'} compared</p>
        </div>
        {([[changed.length, changed.length === 1 ? 'clause differs' : 'clauses differ'], [report.rules_to_review.length, report.rules_to_review.length === 1 ? 'rule to review' : 'rules to review'], [report.labels_affected, report.labels_affected === 1 ? 'label affected' : 'labels affected']] as const).map(([n, text]) => (
          <p key={text} className="text-xs text-slate-700"><span className="block text-3xl leading-none font-semibold text-slate-900 tabular-nums">{n}</span>{text}</p>
        ))}
      </div>
      {simulated && report.compared.note && (
        <p className="rounded-md border border-fuchsia-300 bg-fuchsia-50 p-3 text-xs text-fuchsia-900">{report.compared.note}</p>
      )}

      <div className={`grid items-start gap-6 ${report.rules_to_review.length > 0 ? 'xl:grid-cols-[minmax(0,1fr)_22rem]' : ''}`}>
        <div className="space-y-5">{changed.map((c) => <Clause key={c.clause} change={c} />)}</div>
        {report.rules_to_review.length > 0 && (
          <div className="rounded-lg border border-slate-100 bg-white p-5 text-sm">
            <h4 className="font-semibold text-slate-900">Rules a person must review</h4>
            <p className="mt-1 text-xs text-slate-600">Open the forecast to see which labels would fail.</p>
            <ul className="mt-3 space-y-2">
              {report.rules_to_review.map((r) => (
                <li key={r.rule} className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span className="font-mono text-xs text-slate-900">{r.rule.split('@')[0]}</span>
                  <ForecastLink rule={r.rule} waiting={r.status === 'PROPOSED'} />
                </li>
              ))}
            </ul>
            <details className="mt-4 border-t border-slate-200 pt-3 text-xs">
              <summary className="cursor-pointer text-slate-700">The {report.labels_affected} labels</summary>
              <ul className="mt-2 max-h-64 space-y-1 overflow-y-auto font-mono">
                {report.affected_labels.map((a) => (
                  <li key={a.variant_id} title={a.elements.join(', ')}>{a.variant_id}{a.unresolved_rules.length > 0 ? ' (unknown)' : ''}</li>
                ))}
              </ul>
            </details>
          </div>
        )}
      </div>

      <details className="text-xs text-slate-600">
        <summary className="cursor-pointer">Details of this comparison</summary>
        <p className="mt-2">
          {report.cited.name} ({report.cited.provenance}, as of {report.cited.as_of}) compared with {report.compared.name} ({report.compared.provenance}, as of {report.compared.as_of}) · {report.checker_version}
        </p>
        <ul className="mt-1 space-y-1">
          {report.findings.map((f, i) => (
            <li key={`${f.code}-${f.clause ?? ''}-${i}`}><span className="font-mono">{f.severity} {f.code}</span> {f.clause && `[${f.clause}]`} {f.detail}</li>
          ))}
        </ul>
        <p className="mt-2">{report.notice}</p>
      </details>
    </div>
  )
}

export function ForecastLink({ rule, waiting }: { rule: string; waiting?: boolean }) {
  const id = rule.split('@')[0] ?? rule
  return (
    <a
      className="text-xs underline decoration-slate-400 underline-offset-4 hover:text-accent"
      href={`#forecast?change=${encodeURIComponent(`${waiting ? 'new-rule' : 'rule-text'}:${id}`)}`}
    >
      {waiting ? 'Forecast (not in effect yet)' : 'Forecast'}
    </a>
  )
}
