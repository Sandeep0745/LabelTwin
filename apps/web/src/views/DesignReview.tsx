import { useEffect, useState } from 'react'

type ProofKey = 'new_original' | 'new_large' | 'sibling_original' | 'sibling_large'
type Option = 'original' | 'new_only' | 'both'
const labels: Record<Option, string> = {
  original: 'Keep current layout',
  new_only: 'Enlarge the new pouch header',
  both: 'Enlarge both pouch headers',
}
const order: Option[] = ['original', 'new_only', 'both']
interface Decision {
  option: Option | 'family'
  reason: string
  revisions: {revision_id: string; variant_id: string; status: string}[]
}
interface Comparison {
  sku: {id: string}
  comparison_hash: string
  images: Record<string, string>
  proofs: Record<string, {sku: string; header_pt: number | null; pdf_hash: string | null; verdict: string; blocking: string[]; decoded: {elements?: Record<string, string>} | null}>
  family_search?: {
    status: 'RECOMMEND' | 'ESCALATE'; family_size: number; pairs_checked: number; family_layouts: number
    reopened: string[]; layout: Record<string, string>
    groups: {status?: string; skus: string[]; alternatives: {layout: Record<string, string>; conflicts: string[][]; blocked: string[]; reopened: string[]; risk?: {reasons: string[]; candidate_forecasts?: {pair:string[]; before_mean:number|null; after_mean:number}[]}}[]}[]
  }
  options: Record<Option, {new: ProofKey; sibling: ProofKey; reopened: number; blocked_skus?: string[]; family_conflicts?: string[][]}>
  decision: Decision | null
}

export function DesignReview({ proposal, sibling }: {proposal: string; sibling: string}) {
  const path = '/api/v1/changes/sku-proposals/' + encodeURIComponent(proposal) + '/designs'
  const [report, setReport] = useState<Comparison | null>(null)
  const [choice, setChoice] = useState<Option | 'family' | null>(null)
  const [riskFamily, setRiskFamily] = useState('')
  const [scope, setScope] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    setReport(null)
    setChoice(null)
    setError('')
    const ctrl = new AbortController()
    async function load() {
      const res = await fetch(path + '?sibling=' + encodeURIComponent(sibling) + (scope ? '&risk_family_hash=' + encodeURIComponent(scope) : ''), {signal: ctrl.signal})
      const data = await res.json()
      if (!res.ok) throw new Error(data.error?.message ?? 'Cannot load the comparison.')
      setReport(data)
    }
    load().catch(e => { if (!ctrl.signal.aborted) setError(String(e)) })
    return () => ctrl.abort()
  }, [path, sibling, scope])

  async function forecast(file: File) {
    if (!report || !choice) return
    const layout = Object.fromEntries(Object.entries(report.proofs)
      .filter(([key]) => key.endsWith('_original')).map(([key, proof]) => [proof.sku, key]))
    if (choice === 'family') Object.assign(layout, report.family_search?.layout)
    else {
      layout[report.sku.id] = report.options[choice].new
      layout[sibling] = report.options[choice].sibling
    }
    setBusy(true)
    setError('')
    try {
      const response = await fetch(path + '/forecast?sibling=' + encodeURIComponent(sibling), {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-LabelTwin-CSRF': '1'},
        body: JSON.stringify({layout, model: JSON.parse(await file.text()), lighting: 'bright'}),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error?.message ?? 'Could not forecast this shelf.')
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'}))
      const link = document.createElement('a')
      link.href = url
      link.download = 'change-forecasts-' + proposal + '.json'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setRiskFamily(data.risk_family_hash)
    } catch (e) { setError(String(e)) }
    finally { setBusy(false) }
  }

  async function select() {
    if (!report || !choice || !reason.trim()) return
    setBusy(true)
    setError('')
    try {
      const res = await fetch(path + '/select', {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-LabelTwin-CSRF': '1'},
        body: JSON.stringify({option: choice, reason, sibling, risk_family_hash: scope || null, comparison_hash: report.comparison_hash}),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.error?.message ?? 'Selection failed.')
      setReport({...report, decision: data})
    } catch (e) { setError(String(e)) }
    finally { setBusy(false) }
  }

  return <section className="space-y-4">
    <h2 className="text-lg font-semibold">Label Studio · Pouch design review</h2>
    <form onSubmit={e => {e.preventDefault(); setScope(riskFamily.trim())}} className="flex gap-2">
      <label>Stage 5 family hash (optional) <input value={riskFamily} onChange={e => setRiskFamily(e.target.value)} pattern="sha256:[0-9a-f]{64}" /></label>
      <button type="submit">Apply risk scope</button>
    </form>
    {error && <p role="alert" className="text-red-800">{error}</p>}
    {!report && !error && <p role="status">Rendering and verifying pouch designs…</p>}
    {report && <>
      <p className="text-sm">Compare the printed gauge, header size and barcode checks. Open a PDF to print at actual size.</p>
      {report.family_search && <section className="space-y-2 rounded-md border bg-white p-4">
        <h3 className="font-semibold">Family-wide design recommendation</h3>
        <p>{report.family_search.family_size} US-English pouches share this shelf. {report.family_search.pairs_checked} pairs and {report.family_search.family_layouts} possible header assignments.</p>
        <p className="text-sm">For equal length and lumen count, gauges within 2 Fr require at least a 2 pt difference in printed header size and 1 pt in measured gauge ink height. This is a design heuristic.</p>
        {report.family_search.status === 'ESCALATE' ? <p role="status">Escalate for design review. The search found no verified layout within its limits.</p> : <>
          <p>Fewest existing approvals to reopen among searched layouts: <strong>{report.family_search.reopened.length}</strong></p>
          <ul className="list-disc pl-5">{Object.entries(report.family_search.layout).map(([sku, key]) => {
            const proof = report.proofs[key]!
            return <li key={sku}>{sku} · {proof.header_pt} pt · {sku === report.sku.id ? 'New pouch' : report.family_search!.reopened.includes(sku) ? 'Reopen approval' : 'Keep existing artwork'}{' '}
              <a className="underline" href={path + '/pdf/' + proof.pdf_hash!.slice(7) + '?sibling=' + encodeURIComponent(sibling)} target="_blank" rel="noreferrer">Proof</a></li>
          })}</ul>
          <label><input type="radio" name="pouchDesign" disabled={!!report.decision || busy} checked={(report.decision?.option ?? choice) === 'family'} onChange={() => setChoice('family')} /> Use family recommendation</label>
        </>}
        <details><summary>Inspect the alternatives for each length and lumen count</summary>
          {report.family_search.groups.map(g => <div key={g.skus.join(',')} className="my-2"><strong>{g.skus.join(', ')} · {g.status}</strong><ul>
            {g.alternatives.map((a,i) => <li key={i}>{Object.entries(a.layout).map(([s,k]) => s + ' ' + (report.proofs[k]?.header_pt ?? 'blocked') + ' pt').join(', ')} ·
              {a.blocked.length ? ' Verification blocked: ' + a.blocked.join(', ') : a.conflicts.length ? ' Conflict: ' + a.conflicts.map(p => p.join(' / ')).join(', ') : a.risk?.reasons.length ? ' Risk review: ' + a.risk.reasons.join(', ') : ' Feasible'} · {a.reopened.length} existing approvals to reopen
              {a.risk?.candidate_forecasts && <details><summary>Before and after predicted confusion</summary>
                <ul>{a.risk.candidate_forecasts.map(f => <li key={f.pair.join('/')}>{f.pair.join(' → ')} ·
                  {f.before_mean === null ? ' New pair' : ' ' + (100 * f.before_mean).toFixed(1) + '%'} → {(100 * f.after_mean).toFixed(1)}%</li>)}</ul>
              </details>}</li>)}
          </ul></div>)}
        </details>
      </section>}
      <div className="grid gap-3 xl:grid-cols-3">
        {order.map(id => {
          const option = report.options[id]
          const blocked = !!option.family_conflicts?.length || !!option.blocked_skus?.length || [option.new, option.sibling].some(k => !report.proofs[k] || report.proofs[k].blocking.length > 0)
          return <div key={id} className="space-y-2 rounded-md border border-slate-300 bg-white p-3">
            <label className="flex items-center gap-2 font-semibold">
              <input type="radio" name="pouchDesign" checked={(report.decision?.option ?? choice) === id}
                disabled={!!report.decision || busy || blocked} onChange={() => setChoice(id)} />
              {labels[id]}</label>
            <p className="text-sm">Existing pouch approvals to reopen: <b>{option.reopened}</b></p>
            {option.family_conflicts?.map(pair => <p className="text-xs text-amber-800" key={pair.join('/')} >Header-size conflict: {pair.join(' / ')}</p>)}
            {[option.new, option.sibling].map(key => {
              const proof = report.proofs[key]!
              const pdf = proof.pdf_hash && path + '/pdf/' + proof.pdf_hash.slice(7) + '?sibling=' + encodeURIComponent(sibling)
              return <figure key={key}>
                <figcaption className="text-xs">{key.startsWith('new') ? 'Proposed' : 'Existing'} · {proof.sku}{proof.header_pt && ' · ' + proof.header_pt + ' pt header'}</figcaption>
                {pdf && <a href={pdf} target="_blank" rel="noreferrer"><img className="w-full" alt={'Open ' + proof.sku + ' PDF, ' + labels[id]} src={'data:image/png;base64,' + report.images[key]} /></a>}
                <p className="text-xs text-slate-600">{proof.verdict.replaceAll('_', ' ').toLowerCase()}</p>
                {proof.decoded?.elements?.['01'] && <p className="text-xs text-slate-600">Scanned GTIN · {proof.decoded.elements['01']}</p>}
                {proof.blocking.map(message => <p className="text-xs text-red-800" key={message}>{message}</p>)}
              </figure>
            })}
          </div>
        })}
      </div>
      {report.decision ? <div className="space-y-2 rounded border bg-white p-3">
        <h3 className="font-semibold">Selected: {report.decision.option === 'family' ? 'Family recommendation' : labels[report.decision.option]}</h3>
        <p>{report.decision.reason}</p>
        {report.decision.revisions.map(r => <p key={r.revision_id} className="text-sm">{r.variant_id} · {r.status}{' '}
          <a className="underline" href={'#validation?rev=' + r.revision_id}>Verify artwork</a>{' · '}
          <a className="underline" href={'#review?rev=' + r.revision_id}>Review and evidence</a></p>)}
      </div> : <div className="space-y-2">
        {report.family_search?.family_size === 6 && <label className="block text-sm">
          Download bright-light forecasts for the selected layout using a fitted model
          <input type="file" accept=".json" disabled={!choice || busy} onChange={e => {
            const file = e.currentTarget.files?.[0]
            e.currentTarget.value = ''
            if (file) void forecast(file)
          }} />
        </label>}
        <label className="block text-sm">Selection reason
          <textarea className="block w-full rounded border p-2" maxLength={1000} value={reason} onChange={e => setReason(e.target.value)} />
        </label>
        <button className="rounded bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50" disabled={busy || !choice || !reason.trim() || scope !== riskFamily.trim()} onClick={select}>
          {busy ? 'Saving decision…' : 'Select design and create drafts'}
        </button>
      </div>}
    </>}
  </section>
}
