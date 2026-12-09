// Open regulation alerts (FR-77), shown on every screen. The timer raises them; nobody has to click.
import { useEffect, useState } from 'react'
import { fetchWatch } from '../api/sources'
import { useSession } from './session-context'

export function AlertPill() {
  const { me } = useSession()
  const [open, setOpen] = useState(0)
  const signedIn = me !== null
  useEffect(() => {
    if (!signedIn) return
    let active = true
    const load = () => {
      fetchWatch().then((w) => { if (active) setOpen(w.open_alerts) }).catch(() => undefined)
    }
    load()
    const timer = setInterval(load, 60_000)
    window.addEventListener('regulation-alerts', load)
    return () => {
      active = false
      clearInterval(timer)
      window.removeEventListener('regulation-alerts', load)
    }
  }, [signedIn])
  if (!signedIn || open === 0) return null
  return (
    <a href="#sources" className="rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-900 underline">
      {open} regulation alert{open > 1 ? 's' : ''}
    </a>
  )
}
