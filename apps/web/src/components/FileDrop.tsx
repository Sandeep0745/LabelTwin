// One label file: drop it, or click to choose it. The browser shows pictures itself; PDFs by name.
import { useEffect, useMemo, useState, type DragEvent } from 'react'

export const ACCEPT = '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg'
const MAX_BYTES = 8 * 1024 * 1024

interface Props {
  label: string
  hint?: string
  file: File | undefined
  disabled?: boolean
  onFile: (file: File) => void
  onProblem: (message: string) => void
}

export function FileDrop({ label, hint, file, disabled, onFile, onProblem }: Props) {
  const [over, setOver] = useState(false)
  const url = useMemo(() => (file?.type.startsWith('image/') ? URL.createObjectURL(file) : undefined), [file])
  useEffect(() => () => {
    if (url) URL.revokeObjectURL(url)
  }, [url])

  const take = (f: File | undefined) => {
    if (!f || disabled) return
    if (!/\.(pdf|png|jpe?g)$/i.test(f.name)) onProblem('Use a PDF, PNG or JPG file.')
    else if (f.size > MAX_BYTES) onProblem('This file is larger than 8 MB.')
    else onFile(f)
  }
  const drop = (e: DragEvent) => {
    e.preventDefault()
    setOver(false)
    take(e.dataTransfer.files[0])
  }

  return (
    <label
      onDragOver={(e) => { e.preventDefault(); setOver(true) }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`flex min-h-28 items-center gap-4 rounded-lg border-2 border-dashed px-5 py-4 transition-colors focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent ${disabled ? 'opacity-50' : 'cursor-pointer hover:border-accent'} ${over ? 'border-accent bg-sky-50' : 'border-slate-300 bg-slate-50'}`}
    >
      {url ? (
        <img src={url} alt="" className="h-20 w-28 shrink-0 rounded-sm bg-paper object-cover" />
      ) : (
        <svg viewBox="0 0 24 24" className="h-10 w-10 shrink-0 text-accent" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          {file ? <path d="M6 3h8l4 4v14H6zM14 3v4h4M9 13h6M9 17h6" /> : <path d="M12 16V5m0 0L7.500 9.500M12 5l4.500 4.500M4 16v4h16v-4" />}
        </svg>
      )}
      <span className="min-w-0">
        <span className="block font-semibold text-slate-900">{label}</span>
        <span className="block truncate text-sm text-slate-600">{file ? file.name : (hint ?? 'Drop a PDF, PNG or JPG here, or click to choose one')}</span>
      </span>
      <input type="file" accept={ACCEPT} disabled={disabled} className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; take(f) }} />
    </label>
  )
}
