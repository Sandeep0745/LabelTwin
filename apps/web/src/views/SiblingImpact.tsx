import { useState } from 'react'

interface Proof {
  sku: string
  source: string
  header: string
  font_pt: number
  contrast_range: number
}
interface Proposal {
  proposal_id: string
  candidate: Proof
  siblings: { proof: Proof; matching_fields: string[]; matching_style: string[] }[]
}
const endpoint = '/api/v1/changes/sku-proposals'

function Artwork({ proof, proposalId }: { proof: Proof; proposalId: string }) {
  const path = endpoint + '/' + proposalId + '/proofs/' + encodeURIComponent(proof.sku)
  return <figure className="min-w-0 rounded border border-slate-200 p-3">
    <figcaption className="text-sm font-semibold">{proof.source}</figcaption>
    <a href={path + '/pdf'} target="_blank" rel="noreferrer" aria-label={'Open PDF for ' + proof.sku}>
      <img src={path + '/png'} alt={'Pouch proof for ' + proof.sku} className="my-2 w-full" />
    </a>
    <p className="text-sm">{proof.header}</p>
    <p className="text-xs text-slate-500">Printed header · {proof.font_pt} pt · grayscale contrast span {proof.contrast_range}/255</p>
  </figure>
}

export function SiblingImpact() {
  const [gauge, setGauge] = useState(9)
  const [length, setLength] = useState(20)
  const [lumens, setLumens] = useState(1)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [report, setReport] = useState<Proposal | null>(null)
  const [selected, setSelected] = useState(0)

  async function compare() {
    setBusy(true)
    setError('')
    setReport(null)
    try {
      const response = await fetch(endpoint, {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-LabelTwin-CSRF': '1'},
        body: JSON.stringify({french_size: gauge, length_cm: length, lumen_count: lumens}),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.error?.message ?? 'Could not compare the pouch proofs.')
      setSelected(0)
      setReport(body)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally { setBusy(false) }
  }

  const sibling = report?.siblings[selected]
  return <section className="space-y-3 rounded-md border border-slate-200 bg-white p-4">
    <h3 className="font-semibold">Propose a catheter SKU</h3>
    <p className="text-sm text-slate-600">Compare US-English unit pouches assumed to share a shelf.</p>
    <fieldset disabled={busy} onChange={() => { setReport(null); setError('') }}
      className="flex flex-wrap items-end gap-4 text-sm">
      <label>Gauge (Fr) <select value={gauge} onChange={e => setGauge(Number(e.target.value))}>
        {[8, 9, 10].map(v => <option key={v}>{v}</option>)}</select></label>
      <label>Length (cm) <select value={length} onChange={e => setLength(Number(e.target.value))}>
        {[15, 20].map(v => <option key={v}>{v}</option>)}</select></label>
      <label>Lumens <select value={lumens} onChange={e => setLumens(Number(e.target.value))}>
        {[1, 3].map(v => <option key={v}>{v}</option>)}</select></label>
      <button type="button" onClick={compare} className="rounded bg-slate-900 px-3 py-1.5 text-white">
        {busy ? 'Rendering proofs…' : 'Compare sibling pouches'}
      </button>
    </fieldset>
    {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
    {report && sibling && <>
      <p className="text-sm">Review order uses the number of matching printed identity fields, then
        matching header style. Human selection errors have yet to be measured.</p>
      <label className="block text-sm">Existing pouch to compare <select value={selected}
        onChange={e => setSelected(Number(e.target.value))}>
        {report.siblings.map((s, i) => <option key={s.proof.sku} value={i}>
          {s.proof.sku} · {s.matching_fields.length}/3 identity fields match
        </option>)}</select></label>
      <p className="text-sm">Shared identity fields: {sibling.matching_fields.join(', ') || 'none'}.
        Shared header styling: {sibling.matching_style.join(', ') || 'none'}.</p>
      <div className="grid gap-3 md:grid-cols-2">
        <Artwork proof={sibling.proof} proposalId={report.proposal_id} />
        <Artwork proof={report.candidate} proposalId={report.proposal_id} />
      </div>
      <a href={'#studio?proposal=' + report.proposal_id + '&sibling=' + encodeURIComponent(sibling.proof.sku)}
        className="inline-block rounded bg-slate-900 px-3 py-1.5 text-sm text-white">Compare designs in Label Studio</a>
    </>}
  </section>
}
