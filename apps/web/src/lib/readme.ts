// Reads a README: what its page shows.

const NOTE = /^\*\*(Proposed by AI, not approved yet)\.\*\*([^]*?)(?:\n\s*\n|$)/

/** The README without its title, which the page already shows, and without the note under the title
 *  that says the owner hasn't approved it, which the page shows as a notice. */
export function splitReadme(readme: string): { note: { title: string; text: string } | null; body: string } {
  const text = readme.trim().replace(/^# .*\n*/, "")
  const note = NOTE.exec(text)
  if (!note) return { note: null, body: text }
  return { note: { title: note[1], text: note[2].trim() }, body: text.slice(note[0].length).trim() }
}
