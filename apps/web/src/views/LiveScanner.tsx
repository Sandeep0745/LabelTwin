// Live Scanner (case study approach #9): a camera picture of a label, checked against the approved
// artwork and marked on the spot. The server reads the barcode and compares text and symbols as
// pictures; fixed rules, no AI. A help for a person: nothing is recorded, and it is no line clearance.
import { useEffect, useMemo, useRef, useState } from 'react'
import { fetchLabels, fetchVariants, hashParam } from '../api/labels'
import { checkFrame, fetchTarget, testPhotoUrl, testSheetUrl, type FrameResult, type ScanTarget } from '../api/liveScan'
import { STATE, labelName, mapLabels, type MapLabel } from '../components/label-state'
import { KEEP, codeRows, codeValue, elementName, verdict, type Verdict } from '../components/scan-verdict'
import { ScanOverlay } from '../components/ScanOverlay'
import { useSession } from '../components/session-context'
import { Tracker, shrink } from '../components/track'

type Source = { kind: 'off' } | { kind: 'camera'; device: string | null } | { kind: 'picture'; url: string; name: string; test: boolean }
const OFF: Source = { kind: 'off' }
const MAX_SIDE = 1600
const PANEL = 'rounded-lg border border-slate-100 bg-white p-5'
const BUTTON = 'rounded-md bg-slate-900 px-5 py-2.5 font-semibold text-white disabled:opacity-50'
const QUIET = 'rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-900 hover:border-accent hover:text-accent disabled:opacity-50'
const TONE: Record<Verdict['kind'], string> = {
  search: 'bg-slate-100 text-slate-900',
  align: 'bg-slate-100 text-slate-900',
  checking: 'bg-slate-100 text-slate-900',
  match: 'bg-st-released text-[#04130e]',
  stop: 'bg-st-blocked text-[#1c0508]',
}

/** The picture as JPEG, not larger than the server takes. */
async function toJpeg(from: CanvasImageSource, width: number, height: number): Promise<Blob | null> {
  const k = Math.min(1, MAX_SIDE / Math.max(width, height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * k)
  canvas.height = Math.round(height * k)
  canvas.getContext('2d')?.drawImage(from, 0, 0, canvas.width, canvas.height)
  return new Promise((done) => canvas.toBlob(done, 'image/jpeg', 0.88))
}

function cameraError(err: unknown): string {
  const name = err instanceof Error ? err.name : ''
  if (name === 'NotAllowedError') return 'The browser does not allow the camera. Allow it in the address bar, or show a test label below.'
  if (name === 'NotFoundError') return 'No camera was found. Connect one, or show a test label below.'
  if (name === 'NotReadableError') return 'Another program is using the camera. Close it and try again.'
  return 'The camera could not be opened. It needs https or localhost. A test label below works without it.'
}

function Step({ n, title, state, children }: { n: number; title: string; state: 'done' | 'now' | 'later' | 'wrong'; children?: React.ReactNode }) {
  const mark = { done: 'border-st-released bg-st-released text-[#04130e]', now: 'border-accent text-accent', later: 'border-slate-200 text-slate-500', wrong: 'border-st-blocked bg-st-blocked text-[#1c0508]' }[state]
  return (
    <li className="flex gap-3" aria-current={state === 'now' ? 'step' : undefined}>
      <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 text-sm font-bold ${mark}`}>
        {state === 'done' ? '✓' : state === 'wrong' ? '✕' : n}
      </span>
      <div className="min-w-0 flex-1 pt-0.5">
        <div className={state === 'later' ? 'text-slate-500' : 'font-semibold text-slate-900'}>{title}</div>
        {children}
      </div>
    </li>
  )
}

function Steps({ target, last, view, hover, onHover }: { target: ScanTarget; last: FrameResult | null; view: Verdict; hover: string | null; onHover: (key: string | null) => void }) {
  const found = last !== null && view.kind !== 'search'
  const judged = last?.step === 'CHECKED' || last?.step === 'OTHER_LABEL'
  const wrongCode = found && last.code_differences.length > 0
  return (
    <ol className="space-y-4">
      <Step n={1} title="Show the label" state={found ? 'done' : 'now'} />
      <Step n={2} title="Read the barcode" state={!found ? 'later' : wrongCode ? 'wrong' : 'done'}>
        {found && (
          <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-3 text-sm">
            {codeRows(target.codes).map(([ai, name]) => {
              const seen = last.codes?.[ai]
              const same = seen === target.codes[ai]
              return (
                <div key={ai} className="contents">
                  <dt className="text-slate-600">{name}</dt>
                  <dd className={`font-mono break-all ${same ? 'text-slate-900' : 'font-semibold text-red-700'}`}>
                    {seen === undefined ? 'missing' : codeValue(ai, seen)}{!same && <span className="block font-sans font-normal text-slate-600">expected {codeValue(ai, target.codes[ai] ?? '')}</span>}
                  </dd>
                </div>
              )
            })}
          </dl>
        )}
      </Step>
      <Step n={3} title="Line up the print" state={!found ? 'later' : last.step === 'OTHER_LABEL' ? 'wrong' : judged ? 'done' : 'now'} />
      <Step n={4} title={judged && last.step === 'CHECKED' ? `Compare every part: ${view.sure} of ${target.elements.length}` : 'Compare every part'} state={last?.step !== 'CHECKED' || !found ? 'later' : view.kind === 'match' ? 'done' : view.kind === 'stop' ? 'wrong' : 'now'}>
        {found && last.step === 'CHECKED' && (
          <ul className="mt-2 space-y-0.5 text-sm">
            {target.elements.map((e) => {
              const s = view.states[e.key]
              return (
                <li key={e.key} onMouseEnter={() => onHover(e.key)} onMouseLeave={() => onHover(null)} className={`flex gap-2 rounded px-1.5 py-1 ${hover === e.key ? 'bg-slate-100' : ''}`}>
                  <span aria-label={s === 'OK' ? 'same' : s === 'DIFFERENT' ? 'different' : 'not clear yet'} className={`w-4 shrink-0 text-center font-bold ${s === 'OK' ? 'text-emerald-600' : s === 'DIFFERENT' ? 'text-red-600' : 'text-amber-600'}`}>
                    {s === 'OK' ? '✓' : s === 'DIFFERENT' ? '✕' : '…'}
                  </span>
                  <span className="min-w-0">
                    <span className={s === 'DIFFERENT' ? 'font-semibold text-slate-900' : 'text-slate-700'}>{elementName(e.key)}</span>
                    {s === 'DIFFERENT' && e.text && <span className="block break-words text-slate-600">should read: {e.text}</span>}
                  </span>
                </li>
              )
            })}
          </ul>
        )}
      </Step>
    </ol>
  )
}

export function LiveScanner() {
  const { me } = useSession()
  const signedIn = me !== null
  const [labels, setLabels] = useState<MapLabel[] | null>(null)
  const [picked, setPicked] = useState(() => hashParam('rev'))
  const [target, setTarget] = useState<ScanTarget | null>(null)
  const [source, setSource] = useState<Source>(OFF)
  const [frames, setFrames] = useState<FrameResult[]>([])
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([])
  const [hover, setHover] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const video = useRef<HTMLVideoElement>(null)
  const marks = useRef<SVGGElement>(null)
  const tracker = useRef<Tracker | null>(null)

  useEffect(() => {
    Promise.all([fetchVariants(), fetchLabels(200)])
      .then(([v, l]) => setLabels(mapLabels(v, l).filter((x) => x.revisionId)))
      .catch((e: unknown) => setError(String(e)))
  }, [])
  const choices = useMemo(() => [...(labels ?? [])].sort((a, b) => Number(b.state === 'released') - Number(a.state === 'released')), [labels])
  const rev = picked ?? choices[0]?.revisionId ?? null
  const chosen = choices.find((l) => l.revisionId === rev)

  useEffect(() => {
    if (!rev || !signedIn) return
    let active = true
    fetchTarget(rev)
      .then((t) => { if (active) { setTarget(t); setError(null) } })
      .catch((e: unknown) => { if (active) { setTarget(null); setError(String(e).replace('Error: ', '')) } })
    return () => { active = false }
  }, [rev, signedIn])

  const current = signedIn && target?.revision_id === rev ? target : null
  const ready = current !== null

  // The camera stays open while the source is the camera, also when another label is chosen.
  const device = source.kind === 'camera' ? source.device : undefined
  useEffect(() => {
    if (device === undefined) return
    let active = true
    let stream: MediaStream | undefined
    const open = async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('no camera access')
        const size = { width: { ideal: 1920 }, height: { ideal: 1080 } }
        const next = await navigator.mediaDevices.getUserMedia({ audio: false, video: device ? { ...size, deviceId: { exact: device } } : { ...size, facingMode: { ideal: 'environment' } } })
        if (!active) return next.getTracks().forEach((t) => t.stop())
        stream = next
        if (video.current) {
          video.current.srcObject = next
          await video.current.play()
        }
        setDevices((await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput'))
      } catch (err) {
        if (!active) return
        setError(cameraError(err))
        setSource(OFF)
      }
    }
    void open()
    return () => {
      active = false
      stream?.getTracks().forEach((t) => t.stop())
    }
  }, [device])

  // One picture after the other: the next is taken when the answer to the last one is here.
  const live = source.kind === 'camera'
  useEffect(() => {
    if (!live || !rev || !ready) return
    const stop = new AbortController()
    const canvas = document.createElement('canvas')
    const run = async () => {
      while (!stop.signal.aborted) {
        const v = video.current
        const small = v && !document.hidden ? shrink(v, canvas) : null
        const before = tracker.current?.drift ?? [0, 0]
        const frame = v && small ? await toJpeg(v, v.videoWidth, v.videoHeight) : null
        if (!frame) {
          await new Promise((r) => setTimeout(r, 200))
          continue
        }
        try {
          const r = await checkFrame(rev, frame, stop.signal)
          if (stop.signal.aborted) return
          // The marks jump to the new answer and go on following from there.
          const moved = tracker.current?.drift ?? [0, 0]
          tracker.current = small && r.outline.length === 4 ? new Tracker(small, r.outline, r.frame[0], [moved[0] - before[0], moved[1] - before[1]]) : null
          // Without a barcode the label is gone: the next one starts from nothing.
          setFrames((old) => (r.step === 'SEARCHING' && old.at(-1)?.step === 'SEARCHING' ? [r] : [...old, r].slice(-KEEP)))
          setError(null)
        } catch (err) {
          if (stop.signal.aborted) return
          setError(String(err).replace('Error: ', ''))
          await new Promise((r) => setTimeout(r, 1500))
        }
      }
    }
    void run()
    return () => {
      stop.abort()
      tracker.current = null
    }
  }, [live, rev, ready])

  const width = frames.at(-1)?.frame[0] ?? null
  useEffect(() => {
    if (!live || width === null) return
    const canvas = document.createElement('canvas')
    let seen: Tracker | null = null
    const el = video.current
    if (!el) return
    let id = 0
    const draw = () => {
      id = el.requestVideoFrameCallback(draw)
      const [v, t, g] = [video.current, tracker.current, marks.current]
      if (!v || !t || !g) return
      const now = shrink(v, canvas)
      const matrix = now && t.follow(now, width, t === seen ? 2 : 5)
      seen = t
      if (matrix) g.setAttribute('transform', matrix)
      else g.removeAttribute('transform')
    }
    id = el.requestVideoFrameCallback(draw)
    return () => el.cancelVideoFrameCallback(id)
  }, [live, width])

  const picture = source.kind === 'picture' ? source : null
  useEffect(() => () => { if (picture && !picture.test) URL.revokeObjectURL(picture.url) }, [picture])

  const show = (next: Source) => {
    setFrames([])
    setError(null)
    setSource(next)
  }
  const choose = (id: string) => {
    setPicked(id)
    setFrames([])
    if (source.kind === 'picture') setSource(OFF)
  }
  const checkPicture = async (img: HTMLImageElement) => {
    if (!rev) return
    const frame = await toJpeg(img, img.naturalWidth, img.naturalHeight)
    if (!frame) return setError('This picture could not be read.')
    checkFrame(rev, frame).then((r) => setFrames([r])).catch((e: unknown) => setError(String(e).replace('Error: ', '')))
  }

  // A single frame without a barcode (a blink of the camera) does not clear the marks.
  const useful = frames.filter((f) => f.step !== 'SEARCHING')
  const gone = frames.length > 0 && frames.at(-1)?.step === 'SEARCHING' && (frames.length === 1 || useful.length === 0)
  const last = gone ? null : (useful.at(-1) ?? null)
  const view = current ? verdict(current, gone ? [] : useful, !live) : null
  const waiting = picture !== null && frames.length === 0 && !error

  if (labels !== null && choices.length === 0 && !picked)
    return (
      <section className="space-y-4">
        <h2>Live Scanner</h2>
        <div className={PANEL}>
          <p className="font-semibold text-slate-900">There is no label artwork to compare with yet.</p>
          <p className="mt-1 mb-4 text-slate-600">Describe a product change; the agents draft the new labels, and you can check them here.</p>
          <a href="#agents" className={BUTTON}>Open Agent Run</a>
        </div>
      </section>
    )

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0 flex-1">
          <h2>Live Scanner</h2>
          <p className="mt-1 text-sm text-slate-600">Hold a printed label in front of the camera. Every part is compared with the approved artwork and marked in the picture.</p>
        </div>
        <label className="w-full text-sm sm:w-96">
          <span className="mb-1 block text-slate-600">The label that should be there</span>
          <select value={rev ?? ''} onChange={(e) => choose(e.target.value)} className="w-full rounded-md border border-slate-300 px-3 py-2">
            {picked && !chosen && <option value={picked}>{target?.variant_id ?? picked}</option>}
            {choices.map((l) => <option key={l.variant_id} value={l.revisionId ?? ''}>{l.sku} · {labelName(l)} · {STATE[l.state].text}</option>)}
          </select>
        </label>
      </div>
      {!signedIn && <p className="rounded-md bg-amber-50 px-3 py-2 text-amber-800">Sign in to use the scanner.</p>}
      {error && <div role="alert" className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,2.1fr)_minmax(0,1fr)]">
        <div>
          <div className="relative aspect-video overflow-hidden rounded-lg border border-slate-200 bg-black">
            {source.kind === 'camera' && <video ref={video} muted playsInline aria-label="Camera picture" className="h-full w-full object-contain" />}
            {picture && <img key={picture.url} src={picture.url} alt={picture.name} onLoad={(e) => void checkPicture(e.currentTarget)} onError={() => setError('This picture could not be opened.')} className="h-full w-full object-contain" />}
            {source.kind === 'off' && (
              <div className="flex h-full flex-col items-center justify-center gap-4 p-6 text-center">
                <button type="button" disabled={!ready} onClick={() => show({ kind: 'camera', device: null })} className={`${BUTTON} text-lg`}>Start the camera</button>
                <p className="max-w-[40ch] text-sm text-slate-500">The pictures go only to this computer's VariantSafe server and are not stored.</p>
              </div>
            )}
            {source.kind !== 'off' && view && <ScanOverlay key={`marks ${picture?.url ?? 'camera'}`} result={last} view={view} hover={hover} marks={live ? marks : undefined} />}
            {source.kind !== 'off' && (
              <span className={`absolute top-3 right-3 rounded px-2.5 py-1 text-xs font-bold tracking-wide ${live ? 'bg-st-blocked text-[#1c0508]' : 'bg-st-waiting text-[#1a0f00]'}`}>
                {live ? 'LIVE CAMERA' : picture?.test ? 'SIMULATED PHOTO' : 'SAVED PHOTO'}
              </span>
            )}
          </div>
          {source.kind !== 'off' && view && (
            <div role="status" className={`mt-3 flex flex-wrap items-baseline gap-x-4 gap-y-1 rounded-lg px-5 py-3 transition-colors duration-300 ${TONE[waiting ? 'checking' : view.kind]}`}>
              <span className="text-2xl font-bold [font-stretch:112%]">{waiting ? 'Checking' : picture && view.kind === 'search' ? 'No readable barcode in this picture' : view.title}</span>
              {!waiting && <span>{picture && view.kind === 'search' ? 'Take it closer and sharper, with the whole label in view.' : view.hint}</span>}
            </div>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {live && <button type="button" onClick={() => show(OFF)} className={QUIET}>Stop the camera</button>}
            {live && devices.length > 1 && (
              <select aria-label="Camera" value={source.device ?? devices[0]?.deviceId} onChange={(e) => show({ kind: 'camera', device: e.target.value })} className="rounded-md border border-slate-300 px-2 py-1.5 text-sm">
                {devices.map((d, i) => <option key={d.deviceId} value={d.deviceId}>{d.label || `Camera ${i + 1}`}</option>)}
              </select>
            )}
            {picture && <button type="button" disabled={!ready} onClick={() => show({ kind: 'camera', device: null })} className={QUIET}>Start the camera</button>}
            <label className={`${QUIET} cursor-pointer focus-within:outline-2 focus-within:outline-accent`}>
              Open a photo
              <input type="file" accept="image/jpeg,image/png" disabled={!ready} className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) show({ kind: 'picture', url: URL.createObjectURL(f), name: f.name, test: false }) }} />
            </label>
            {current && <a href={testSheetUrl(current.revision_id)} target="_blank" rel="noreferrer" className={QUIET}>Print test labels</a>}
          </div>
        </div>

        <div className={PANEL}>
          {current && view ? <Steps target={current} last={last} view={view} hover={hover} onHover={setHover} /> : <p className="text-sm text-slate-600">{signedIn && !error ? 'Loading the approved artwork' : 'No label loaded'}</p>}
        </div>
      </div>

      {current && (
        <div>
          <h3 className="mb-2 font-semibold text-slate-900">Without a camera: show a test label</h3>
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
            {current.tests.map((t) => {
              const src = testPhotoUrl(current.revision_id, t.id)
              const on = picture?.url === src
              return (
                <li key={t.id}>
                  <button type="button" aria-pressed={on} onClick={() => show({ kind: 'picture', url: src, name: t.title, test: true })} className={`w-full rounded-md border-2 p-1.5 text-left ${on ? 'border-accent' : 'border-transparent hover:border-slate-300'}`}>
                    <img loading="lazy" src={src} alt="" className="aspect-video w-full rounded-sm object-cover" />
                    <span className="mt-1 block text-sm text-slate-700">{t.title}</span>
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      )}
      {current && <p className="text-xs text-slate-500">{current.notice}</p>}
    </section>
  )
}
