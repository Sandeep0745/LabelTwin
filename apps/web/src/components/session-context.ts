// Session context and hook, kept apart from components so Fast Refresh keeps working.
import { createContext, useContext } from 'react'
import type { Me } from '../api/governance'

export interface SessionValue {
  me: Me | null
  refresh: () => void
}

export const SessionContext = createContext<SessionValue>({ me: null, refresh: () => undefined })

export const useSession = () => useContext(SessionContext)
