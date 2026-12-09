import type { HealthState } from '../api/health'
import { StatusBadge } from '../components/StatusBadge'
import { VIEWS } from './registry'

export function SystemStatus({ health }: { health: HealthState }) {
  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">System status</h2>
        <p className="text-sm text-slate-600">
          What is running, and which requirement each screen serves. Rules and phrases carry AI-provisional review; demo accounts are simulated.
        </p>
      </div>

      {health.kind === 'ok' && (
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 rounded-md border border-slate-200 bg-white p-4 text-sm sm:grid-cols-3">
          {[
            ['API version', health.data.version],
            ['Environment', health.data.app_env],
            ['Database', `${health.data.database.dialect} · ${health.data.database.status}`],
            ['Schema revision', health.data.database.schema_revision ?? 'not migrated'],
            ['AI requests', health.data.ai_requests_enabled ? 'enabled' : 'off (recorded or hand-written examples)'],
            ['Data mode', health.data.demo_data_only ? 'synthetic/public only' : 'UNRESTRICTED'],
          ].map(([k, v]) => (
            <div key={k}>
              <dt className="text-slate-500">{k}</dt>
              <dd className="font-medium text-slate-900">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      <ul className="grid gap-3 md:grid-cols-2">
        {VIEWS.map((v) => (
          <li key={v.id}>
            <a href={`#${v.id}`} className="block h-full rounded-md border border-slate-200 bg-white p-4 hover:border-slate-400">
              <div className="flex items-center justify-between">
                <span className="font-medium text-slate-900">{v.title}</span>
                <StatusBadge state={v.state} />
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {v.persona} · {v.requirement}
              </p>
            </a>
          </li>
        ))}
      </ul>
    </section>
  )
}
