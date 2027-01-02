// The Graph tab: where a pipeline's data comes from, the tables and exports it becomes, and
// where it goes. Drawn from the API's graph, with the same content as text below it.

import type { Graph, GraphNode } from "@/api/pipelines"
import { MermaidGraph } from "@/components/MermaidGraph"
import { cx, focusRing } from "@/lib/utils"

const kindNames: Record<GraphNode["kind"], string> = {
  source: "Source",
  ingest: "Ingest",
  intermediate: "Intermediate",
  transform: "Transform",
  export: "Export",
  destination: "Destination",
}

export function DataFlowView({ graph }: { graph: Graph }) {
  return (
    <div className="pt-6">
      <p className="max-w-[65ch] text-detail text-quiet">
        This pipeline's tables and dbt models, and how data flows through them from source to destination.
      </p>
      <div className="mt-4 rounded-card border border-rule bg-panel p-4 sm:p-6">
        <MermaidGraph source={toMermaid(graph)} label="Data flow graph. The same content is below, as text." />
      </div>
      <details className="mt-4 text-detail">
        <summary className={cx("w-fit cursor-pointer rounded-sm font-medium", focusRing)}>Data flow as text</summary>
        <ul className="mt-3 max-w-[70ch] list-disc space-y-1.5 pl-5">
          {graph.nodes.map((node) => (
            <li key={node.id} className="[overflow-wrap:anywhere]">
              <span className="text-quiet">{kindNames[node.kind]}:</span>{" "}
              <span className="font-medium">{node.label}</span>
              <Targets graph={graph} node={node} />
            </li>
          ))}
        </ul>
      </details>
    </div>
  )
}

/** What a node sends its data to. A list, because a name can contain commas. */
function Targets({ graph, node }: { graph: Graph; node: GraphNode }) {
  const ids = graph.edges.filter((e) => e.source === node.id).map((e) => e.target)
  const targets = graph.nodes.filter((n) => ids.includes(n.id))
  if (!targets.length) return null
  return (
    <>
      <span className="text-quiet">, which goes to:</span>
      <ul className="mt-1 list-[circle] space-y-1 pl-5">
        {targets.map((t) => (
          <li key={t.id}>{t.label}</li>
        ))}
      </ul>
    </>
  )
}

/** The graph as Mermaid source, from left to right. The node IDs can contain anything, so Mermaid gets
 *  its own, by position. The `kind-` classes are the steps' colors, in index.css. */
function toMermaid(graph: Graph): string {
  const ids = new Map(graph.nodes.map((node, i) => [node.id, `n${i}`]))
  const column = columns(graph)
  // Each extra dash makes an arrow one column longer.
  const arrow = (from: string, to: string) => `${"-".repeat(Math.max(1, column[to] - column[from]) + 1)}>`
  return [
    "flowchart LR",
    ...graph.nodes.map((n) => `${ids.get(n.id)}["<small>${kindNames[n.kind]}</small><br/>${escapeLabel(n.label)}"]`),
    ...graph.nodes.map((n) => `class ${ids.get(n.id)} kind-${n.kind}`),
    ...graph.edges.map((e) => `${ids.get(e.source)} ${arrow(e.source, e.target)} ${ids.get(e.target)}`),
  ].join("\n")
}

/** Each node's column: as far left as its step allows, and to the right of everything it reads. Without
 *  this, Mermaid puts two tables of the same step in different columns. */
function columns({ nodes, edges }: Graph): Record<string, number> {
  const first = { source: 0, ingest: 1, intermediate: 2, transform: 2, export: 3, destination: 0 }
  const column = Object.fromEntries(nodes.map((n) => [n.id, first[n.kind]]))
  // One round for each node is enough, and stops if a README's lines go in a circle.
  for (const _ of nodes) for (const e of edges) column[e.target] = Math.max(column[e.target], column[e.source] + 1)
  return column
}

/** Everything but letters, digits and spaces as a character code, so Mermaid can't read it as syntax. */
function escapeLabel(label: string): string {
  return label.replace(/[^\p{L}\p{N} ]/gu, (char) => `#${char.codePointAt(0)};`)
}
