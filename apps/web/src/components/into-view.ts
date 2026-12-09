/** A ref for a result that appears below the form: the page moves to it once. */
export function intoView(element: HTMLElement | null) {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches
  element?.scrollIntoView({ block: 'start', behavior: calm ? 'auto' : 'smooth' })
}
