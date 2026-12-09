// Label text with its glossary terms marked. Pointing at a term lights up the same term in every language.
import type { GlossaryTerm } from '../api/translations'

const letter = /\p{L}/u

function split(text: string, language: string, terms: GlossaryTerm[]): { text: string; term: string | null }[] {
  const low = text.toLowerCase()
  const hits: { at: number; end: number; term: string }[] = []
  for (const t of terms)
    for (const form of (language === 'en' ? t.en : language === 'de' ? t.de : t.fr) ?? [])
      for (let at = low.indexOf(form.toLowerCase()); at >= 0; at = low.indexOf(form.toLowerCase(), at + 1)) {
        const end = at + form.length
        if (!letter.test(text[at - 1] ?? '') && !letter.test(text[end] ?? '')) hits.push({ at, end, term: t.key })
      }
  hits.sort((a, b) => a.at - b.at || b.end - a.end)
  const out: { text: string; term: string | null }[] = []
  let done = 0
  for (const h of hits) {
    if (h.at < done) continue
    if (h.at > done) out.push({ text: text.slice(done, h.at), term: null })
    out.push({ text: text.slice(h.at, h.end), term: h.term })
    done = h.end
  }
  if (done < text.length) out.push({ text: text.slice(done), term: null })
  return out
}

export function GlossaryText({ text, language, terms, lit, onLight }: {
  text: string
  language: string
  terms: GlossaryTerm[]
  lit: string | null
  onLight: (term: string | null) => void
}) {
  return (
    <span lang={language}>
      {split(text, language, terms).map((s, i) =>
        s.term === null ? <span key={i}>{s.text}</span> : (
          <span
            key={i}
            onMouseEnter={() => onLight(s.term)}
            onMouseLeave={() => onLight(null)}
            className={`rounded-sm underline decoration-accent/60 decoration-dotted underline-offset-4 transition-colors ${lit === s.term ? 'bg-accent text-accent-ink' : ''}`}
          >
            {s.text}
          </span>
        ),
      )}
    </span>
  )
}
