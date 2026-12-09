// FR-74: shown on every screen. Kept client-side so it renders even when the API is down.
// Wording must match PROJECT.md §0 exactly.
export const SAFETY_NOTICE =
  'Engineering prototype using synthetic/public test data. Checks selected, reviewed rules only. ' +
  'Not validated for regulated use and does not certify medical-device compliance.'

export function SafetyBanner() {
  return (
    <div role="note" className="border-t border-amber-200 bg-amber-50 px-4 py-1.5 text-center text-xs text-amber-800">
      {SAFETY_NOTICE}
    </div>
  )
}
