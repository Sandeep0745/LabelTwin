// One click instead of looking for a file: labels made by the app with a known change.
import { useEffect, useState } from 'react'
import { fetchSamples, type SampleFile } from '../api/compliance'

interface Props {
  use: SampleFile['use']
  signedIn: boolean
  disabled: boolean
  active: string | undefined
  onPick: (id: string) => void
}

export function SampleFiles({ use, signedIn, disabled, active, onPick }: Props) {
  const [samples, setSamples] = useState<SampleFile[]>([])
  useEffect(() => {
    let on = true
    if (signedIn) fetchSamples(use).then((s) => on && setSamples(s)).catch(() => on && setSamples([]))
    return () => { on = false }
  }, [use, signedIn])
  if (samples.length === 0) return null
  return (
    <div>
      <p className="mb-2 text-sm text-slate-600">Or try a sample. The app makes it from {use === 'check' ? 'the current version of this label' : 'one of the current labels'}, with a known change.</p>
      <ul className="flex flex-wrap gap-2">
        {samples.map((s) => (
          <li key={s.id}>
            <button
              type="button"
              disabled={disabled}
              aria-pressed={active === s.id}
              onClick={() => onPick(s.id)}
              className={`rounded-md border px-3 py-2 text-left text-sm hover:border-accent disabled:opacity-50 ${active === s.id ? 'border-accent bg-sky-50' : 'border-slate-300'}`}
            >
              <span className="block font-semibold text-slate-900">{s.title}</span>
              <span className="block text-slate-500">{s.what}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
