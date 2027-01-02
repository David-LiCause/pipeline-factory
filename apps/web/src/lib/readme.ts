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

// The rest reads the headings of Workflow Factory's READMEs, for the results tabs that aren't shown yet.

interface ReadmeSection {
  heading: string // without its `## `; "" for what comes before the first one
  body: string
}

/** The README split at its `## ` headings, without its `# ` title. Lines in code fences aren't headings. */
function sections(readme: string): ReadmeSection[] {
  const result: { heading: string; lines: string[] }[] = [{ heading: "", lines: [] }]
  let fenced = false
  for (const line of readme.split("\n")) {
    if (/^\s*(```|~~~)/.test(line)) fenced = !fenced
    else if (!fenced && line.startsWith("# ")) continue
    else if (!fenced && line.startsWith("## ")) {
      result.push({ heading: line.slice(3).trim(), lines: [] })
      continue
    }
    result[result.length - 1].lines.push(line)
  }
  return result.map(({ heading, lines }) => ({ heading, body: lines.join("\n").trim() }))
}

/** The first two sentences of a section's opening paragraph, as Markdown on one line, or "" if it
 *  opens with something else, such as its table. */
export function sectionIntro(readme: string, heading: string): string {
  const body = sections(readme).find((s) => s.heading === heading)?.body ?? ""
  const paragraph = body.split(/\n\s*\n/).find((p) => !p.startsWith("**Disabled for now:**")) ?? ""
  if (/^\s*([|#>]|[-*] |```|~~~)/.test(paragraph)) return ""
  return paragraph.replace(/\s+/g, " ").trim().split(/(?<=[.!?]) (?=[A-Z])/).slice(0, 2).join(" ")
}

export interface IntegrationTests {
  intro: string // what comes before the list, if anything
  checks: { name: string; text: string }[] // "Works on the live web", "fetches a real page…"
}

/** What the Integration tests section says the tests check: its `- **Name:** what it does.` list. */
export function readmeIntegrationTests(readme: string): IntegrationTests {
  const body = sections(readme).find((s) => s.heading === "Integration tests")?.body ?? ""
  const intro: string[] = []
  const checks: IntegrationTests["checks"] = []
  // Paragraphs and lists are split by blank lines, and a list item's next lines are indented.
  for (const block of body.split(/\n\s*\n/)) {
    const items = block.split(/^- /m).map((item) => item.replace(/\s+/g, " ").trim()).filter(Boolean)
    if (block.startsWith("- ")) {
      for (const item of items) {
        const [, name, text] = /^\*\*(.+?):\*\* (.+)$/.exec(item) ?? [null, "", item]
        checks.push({ name, text })
      }
    } else if (!checks.length && !block.startsWith("**")) intro.push(items.join(" ")) // not a "Disabled for now" note
  }
  return { intro: intro.join(" "), checks }
}

/** Whether the README says that using this is free: its Cost metrics don't apply for that reason. */
export function isFree(readme: string): boolean {
  const body = sections(readme).find((s) => s.heading === "Cost metrics")?.body ?? ""
  return body.startsWith("**Not applicable:**") && /\bfree\b/i.test(body)
}
