// Draws a graph from its Mermaid source. Colors that the source sets are kept.

import { useEffect, useId, useRef, useState } from "react"

// Nodes are white with grey borders, unless they have a `kind-` class, which takes that kind's
// tint from index.css. The theme variables need literal values, not CSS variables.
const themeVariables = {
  background: "#ffffff",
  primaryColor: "#ffffff",
  primaryTextColor: "#171717",
  primaryBorderColor: "#d4d4d4",
  lineColor: "#8a8a8a",
  fontFamily: '"Inter", system-ui, sans-serif',
  fontSize: "14px",
}
const themeCSS = `
  .node rect, .node polygon { stroke-width: 1px; }
  .node rect { rx: 8px; ry: 8px; }
  .nodeLabel { font-weight: 500; }
  .nodeLabel small { font-size: 12px; }
  .node[class*="kind-"] rect { fill: var(--kind-fill); stroke: var(--kind-rule); }
  .node[class*="kind-"] .nodeLabel { color: var(--kind-text); }
  .node[class*="kind-"] .nodeLabel small { color: var(--kind-quiet); }
`

const MIN_SCALE = 0.85 // 14px labels stay near 12px

/** `label` names the graph for screen readers. */
export function MermaidGraph({ source, label = "Graph" }: { source: string; label?: string }) {
  const id = `mermaid-${useId().replace(/[^a-zA-Z0-9]/g, "")}`
  const [svg, setSvg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [cutOff, setCutOff] = useState(false)
  const frame = useRef<HTMLDivElement>(null)

  // A wide graph shrinks to fit only while its labels stay readable. Past that it scrolls sideways.
  useEffect(() => {
    const el = frame.current
    const drawing = el?.querySelector("svg")
    if (!el || !drawing) return
    drawing.style.minWidth = `${drawing.viewBox.baseVal.width * MIN_SCALE}px`
    const resized = new ResizeObserver(() => setCutOff(el.scrollWidth > el.clientWidth))
    resized.observe(el)
    return () => resized.disconnect()
  }, [svg])

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        // Loaded on demand: mermaid is large and only this view needs it.
        const mermaid = (await import("mermaid")).default
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: "strict",
          theme: "base",
          themeVariables,
          themeCSS,
          flowchart: { wrappingWidth: 320 }, // a table's name can't wrap, so leave room for a long one
        })
        // Mermaid measures the labels, so the font has to be there first.
        await document.fonts.load('500 14px "Inter"')
        const result = await mermaid.render(id, source)
        if (!cancelled) {
          setSvg(result.svg)
          setError(null)
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e))
      }
    })()
    return () => {
      cancelled = true
    }
  }, [id, source])

  if (error) return <p role="alert" className="text-detail text-fail">Couldn't draw the graph: {error}</p>
  if (!svg) return <p className="text-detail text-quiet">Drawing the graph…</p>
  return (
    <>
      {cutOff && <p className="mb-3 text-label text-quiet">Scroll sideways to see the whole graph.</p>}
      <div
        ref={frame}
        role="group"
        aria-label={label}
        tabIndex={0}
        className="overflow-x-auto rounded-control [&_svg]:mx-auto [&_svg]:block [&_svg]:h-auto"
        // Mermaid's own output, with securityLevel "strict".
        dangerouslySetInnerHTML={{ __html: svg }}
      />
    </>
  )
}
