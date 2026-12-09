// Sign-in state shared by every view (FR-51). Demo accounts are SIMULATED; roles come from the server.
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { fetchMe, login, logout, type Me } from '../api/governance'
import { SessionContext, useSession } from './session-context'

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const refresh = useCallback(() => {
    fetchMe().then(setMe).catch(() => setMe(null))
  }, [])
  useEffect(refresh, [refresh])
  return <SessionContext.Provider value={{ me, refresh }}>{children}</SessionContext.Provider>
}

const USERS = ['engineer', 'ra', 'qa', 'auditor', 'operator']

export function SessionBox() {
  const { me, refresh } = useSession()
  const [user, setUser] = useState('engineer')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  if (me) {
    return (
      <div className="flex items-center gap-2 text-sm">
        <span className="px-1 text-slate-700">
          {me.display_name} · <b>{me.role}</b>
        </span>
        <button type="button" onClick={() => void logout().finally(refresh)} className="rounded-md border border-slate-300 px-3 py-1.5 hover:bg-slate-100">
          Sign out
        </button>
      </div>
    )
  }
  return (
    <form
      className="flex flex-wrap items-center gap-2 text-sm"
      onSubmit={(e) => {
        e.preventDefault()
        setError(null)
        login(user, password)
          .then(() => {
            setPassword('')
            refresh()
          })
          .catch((err: unknown) => setError(String(err)))
      }}
    >
      <select aria-label="Demo user" value={user} onChange={(e) => setUser(e.target.value)} className="rounded-md border border-slate-300 bg-white px-2 py-1.5">
        {USERS.map((u) => (
          <option key={u}>{u}</option>
        ))}
      </select>
      <input aria-label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="password" className="w-32 rounded-md border border-slate-300 bg-white px-2 py-1.5" />
      <button type="submit" className="rounded-md bg-slate-900 px-3 py-1.5 font-semibold text-white">Sign in</button>
      {error && <span className="text-red-700">{error.replace('Error: ', '')}</span>}
    </form>
  )
}
