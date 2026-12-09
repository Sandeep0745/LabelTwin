// The mark is a small DataMatrix: a solid L, a dashed opposite edge, and a check in the data area.
export function Logo({ className = 'h-8 w-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden="true">
      <path d="M1 1h2v12h12v2H1z" fill="var(--color-accent)" />
      <path d="M5 1h2v2H5zM9 1h2v2H9zM13 1h2v2h-2zM13 5h2v2h-2zM13 9h2v2h-2z" fill="var(--color-accent)" opacity=".55" />
      <path d="m5.2 7.6 2 2 3.6-4" fill="none" stroke="var(--color-slate-900)" strokeWidth="1.6" />
    </svg>
  )
}
