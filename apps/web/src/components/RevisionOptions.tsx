// Revision picker options, grouped by change (newest change first) so old drafts don't bury the
// current work. Finished revisions (superseded / rejected / abstained) are hidden unless selected.
import type { LabelSummary } from '../api/labels'

const FINISHED = new Set(['SUPERSEDED', 'REJECTED', 'ABSTAINED'])

export function RevisionOptions({ labels, selected }: { labels: LabelSummary[]; selected: string }) {
  const groups = new Map<string, LabelSummary[]>()
  for (const l of labels) {
    if (FINISHED.has(l.status) && l.revision_id !== selected) continue
    const key = l.change_request_id ?? 'No change (current-state drafts)'
    groups.set(key, [...(groups.get(key) ?? []), l])
  }
  return (
    <>
      {[...groups.entries()].map(([change, items]) => (
        <optgroup key={change} label={change}>
          {items.map((l) => (
            <option key={l.revision_id} value={l.revision_id}>
              {l.variant_id} · {l.status} · {l.revision_id}
            </option>
          ))}
        </optgroup>
      ))}
    </>
  )
}
