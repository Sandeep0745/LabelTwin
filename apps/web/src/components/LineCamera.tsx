import { useEffect, useRef, useState } from 'react'

type CaptureSlot = 'pouch' | 'carton' | 'mock_product'

export function LineCamera({ full, onCapture }: {
  full: boolean
  onCapture: (slot: CaptureSlot, file: File) => void
}) {
  const [open, setOpen] = useState(false)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')
  const video = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    if (!open) return
    let active = true
    let stream: MediaStream | undefined
    async function start() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access requires HTTPS or localhost.')
        const next = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } },
          audio: false,
        })
        if (!active) { next.getTracks().forEach(track => track.stop()); return }
        stream = next
        if (video.current) { video.current.srcObject = next; await video.current.play() }
      } catch (err) {
        if (active) { setError(String(err)); setOpen(false) }
      }
    }
    void start()
    return () => { active = false; stream?.getTracks().forEach(track => track.stop()) }
  }, [open])

  async function capture(slot: CaptureSlot) {
    const frame = video.current
    if (!frame || !ready || !frame.videoWidth) return
    const canvas = document.createElement('canvas')
    canvas.width = frame.videoWidth
    canvas.height = frame.videoHeight
    const context = canvas.getContext('2d')
    if (!context) { setError('Could not capture this frame.'); return }
    context.drawImage(frame, 0, 0)
    const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/png'))
    if (video.current !== frame) return
    if (!blob || blob.size > 8 * 1024 * 1024) { setError('Frame exceeds the capture limit or could not be encoded.'); return }
    onCapture(slot, new File([blob], slot + '-camera.png', { type: 'image/png' }))
    setError('')
  }

  return <div className="grid gap-2">
    <button type="button" className="justify-self-start rounded border px-3 py-1" onClick={() => { setError(''); setReady(false); setOpen(!open) }}>{open ? 'Close camera' : 'Open camera'}</button>
    {open && <>
      <video ref={video} muted playsInline onLoadedData={() => setReady(true)} className="max-h-56 rounded" aria-label="Live packaging camera" />
      <div className="flex gap-3">
        <button type="button" disabled={!ready} onClick={() => void capture('pouch')}>Capture pouch</button>
        <button type="button" disabled={!ready} onClick={() => void capture('carton')}>Capture carton</button>
        {full && <button type="button" disabled={!ready} onClick={() => void capture('mock_product')}>Capture token</button>}
      </div>
    </>}
    {error && <p role="alert">{error}</p>}
  </div>
}

export function CaptureDownload({ file }: { file?: File }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    if (!file) { setUrl(''); return }
    const next = URL.createObjectURL(file)
    setUrl(next)
    return () => URL.revokeObjectURL(next)
  }, [file])
  return file && url ? <a href={url} download={file.name} className="text-sm underline">Save {file.name}</a> : null
}
