// Speak a request instead of typing it (browser speech recognition). It only fills the text box: the
// person reads the text and sends it like typed text. Hidden where the browser has no such service.
import { useEffect, useRef, useState } from 'react'

interface Recognition {
  lang: string
  interimResults: boolean
  start: () => void
  abort: () => void
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
}
type Speech = { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }

const PROBLEM: Record<string, string> = {
  'not-allowed': 'The browser has no permission to use the microphone.',
  'no-speech': 'Nothing was heard. Try again.',
  network: 'Speech recognition needs the internet. Please type instead.',
}

export function MicButton({ onText, disabled }: { onText: (text: string) => void; disabled?: boolean }) {
  const [listening, setListening] = useState(false)
  const [problem, setProblem] = useState('')
  const active = useRef<Recognition | null>(null)
  useEffect(() => () => active.current?.abort(), [])

  const speech = window as unknown as Speech
  const Service = speech.SpeechRecognition ?? speech.webkitSpeechRecognition
  if (!Service) return null

  const listen = () => {
    if (listening) {
      active.current?.abort()
      return
    }
    const r = new Service()
    r.lang = 'en-US'
    r.interimResults = false
    r.onresult = (e) => {
      const text = Array.from(e.results).map((x) => x[0]?.transcript ?? '').join(' ').trim()
      if (text) onText(text)
    }
    r.onerror = (e) => {
      if (e.error !== 'aborted') setProblem(PROBLEM[e.error] ?? 'Speech recognition failed. Please type instead.')
    }
    r.onend = () => setListening(false)
    active.current = r
    setProblem('')
    setListening(true)
    r.start()
  }

  return (
    <span className="inline-flex items-center gap-2">
      <button
        type="button"
        disabled={disabled}
        aria-pressed={listening}
        onClick={listen}
        title="Speak in English, then check the text. The browser may send the sound to its maker’s speech service (Chrome: Google). Do not say confidential things."
        className={`rounded border px-3 py-1.5 disabled:opacity-50 ${listening ? 'border-red-400 bg-red-50 text-red-800' : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'}`}
      >
        {listening ? 'Listening… (click to stop)' : '🎤 Speak'}
      </button>
      {problem && <span className="text-xs text-red-800">{problem}</span>}
    </span>
  )
}
