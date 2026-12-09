// A file's SHA-256 as a pattern: 64 squares, one per digit, so two files never look the same by rule
// and a person can see at a glance that both signatures belong to the file on the screen.
export function Fingerprint({ hash, size = 56, quiet = false }: { hash: string | null; size?: number; quiet?: boolean }) {
  const digits = [...(hash ?? '').replace('sha256:', '')].slice(0, 64)
  return (
    <svg viewBox="0 0 8 8" width={size} height={size} role="img" aria-label={`Fingerprint ${digits.slice(0, 8).join('')}`} className="shrink-0 rounded-sm bg-rail">
      {digits.map((d, i) => (
        <rect
          key={i} x={(i % 8) + 0.06} y={Math.floor(i / 8) + 0.06} width="0.88" height="0.88" rx="0.12"
          fill={quiet ? 'var(--color-slate-500)' : 'var(--color-accent)'} opacity={0.05 + (parseInt(d, 16) / 15) ** 1.6 * 0.95}
        />
      ))}
    </svg>
  )
}
