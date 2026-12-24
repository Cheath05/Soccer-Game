/** A club's initials on a disc, where a crest would be. */
export function Crest({ name, size = 36, mine = false }: { name: string; size?: number; mine?: boolean }) {
  const words = name.replace(/\b(FC|AFC|CF|SC|CD|AC|AS|SV|FK|IF|BK)\b\.?/g, '').trim().split(/\s+/).filter(Boolean)
  const initials = (words.length >= 2 ? words[0][0] + words[1][0] : (words[0] ?? name).slice(0, 2)).toUpperCase()
  return (
    <span className="fs-crest" data-mine={mine || undefined} style={{ width: size, height: size, fontSize: size * 0.42 }} aria-hidden="true">
      {initials}
    </span>
  )
}
