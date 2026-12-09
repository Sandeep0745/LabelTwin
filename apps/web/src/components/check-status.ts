import type { ElementStatus } from '../api/compliance'

/** How one required element is shown. The colour always comes with an icon and a word. */
export const STATUS: Record<ElementStatus, { text: string; color: string; icon: string; bad: boolean; dashed: boolean }> = {
  FOUND: { text: 'Found', color: 'var(--color-st-released)', icon: 'm4 8.500 2.800 2.800L12 5.500', bad: false, dashed: false },
  MISSING: { text: 'Missing', color: 'var(--color-st-blocked)', icon: 'M5 5l6 6M11 5l-6 6', bad: true, dashed: true },
  MISMATCH: { text: 'Different', color: 'var(--color-st-blocked)', icon: 'M5 5l6 6M11 5l-6 6', bad: true, dashed: false },
  NOT_APPROVED: { text: 'Wording not approved', color: 'var(--color-st-blocked)', icon: 'M8 4v5M8 11.500v.500', bad: true, dashed: false },
  UNKNOWN: { text: 'Confirm by eye', color: 'var(--color-st-waiting)', icon: 'M8 4v5M8 11.500v.500', bad: false, dashed: true },
}
