// Mirrors GET /health in apps/api/labeltwin_api/main.py.
export interface Health {
  status: 'ok' | 'degraded'
  version: string
  app_env: string
  database: { status: 'ok' | 'error'; dialect: string; schema_revision: string | null }
  ai_requests_enabled: boolean
  demo_data_only: boolean
  safety_notice: string
}

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const res = await fetch('/health', { signal })
  if (!res.ok) throw new Error(`API returned ${res.status}`)
  return (await res.json()) as Health
}

export type HealthState =
  | { kind: 'loading' }
  | { kind: 'ok'; data: Health }
  | { kind: 'down'; error: string }
