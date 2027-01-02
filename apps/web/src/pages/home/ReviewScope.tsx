// What people review in every pipeline, and what AI builds: docs/images/human-vs-ai-scope.svg as real
// text. Change both together.

import { RiRobot2Line, RiUserLine } from "@remixicon/react"
import type { CSSProperties, ReactNode } from "react"

import { cx } from "@/lib/utils"

/** A part's place in the sequence, which sets how far into the scroll it arrives (index.css). */
const order = (i: number) => ({ "--i": i }) as CSSProperties

const inReadme = ["Product intent", "Data flow", "Business rules"]
const metrics = ["Cost metrics", "Test coverage metrics"]

/** 80% of the page column, indented like the steps. Green is the human scope and blue is the AI scope. */
export function ReviewScope() {
  const label = "flex items-center gap-1.5 font-medium"
  const scope = "scroll-scope-part rounded-control border border-kind-rule bg-kind-fill px-3.5 py-3 text-kind-text"
  return (
    <figure
      aria-label="The human scope and AI scope of each pipeline"
      className="scroll-scope mt-8 text-detail sm:ml-8 sm:w-4/5 lg:ml-10 sm:min-w-[32.5rem]"
    >
      <div className="scroll-scope-part @container overflow-hidden rounded-card border border-rule bg-panel">
        <h3 className="border-b border-rule px-5 py-2.5 text-name font-medium">Pipeline</h3>
        {/* The scopes sit side by side in a frame of 24rem or more, and stack in a narrower one. */}
        <div className="grid gap-2 p-2 @sm:grid-cols-[3fr_2fr]">
          <div data-scope="human" className={scope} style={order(1)}>
            <p className={label}>
              <RiUserLine className="size-4 shrink-0 text-kind-mark" aria-hidden />
              Human scope
            </p>
            <ul className="mt-2 space-y-1.5">
              <li>
                <Item i={2}>
                  README.md <span className="text-kind-quiet">(structured, templatized)</span>
                </Item>
                <ul className="mt-1.5 space-y-1.5 pl-5">
                  {inReadme.map((part, i) => (
                    <li key={part}>
                      <Item i={i + 3} hollow>
                        {part}
                      </Item>
                    </li>
                  ))}
                </ul>
              </li>
              {metrics.map((name, i) => (
                <li key={name}>
                  <Item i={i + 3 + inReadme.length}>{name}</Item>
                </li>
              ))}
            </ul>
          </div>
          <div data-scope="ai" className={scope} style={order(3 + inReadme.length + metrics.length)}>
            <p className={label}>
              <RiRobot2Line className="size-4 shrink-0 text-kind-mark" aria-hidden />
              AI scope
            </p>
            <ul className="mt-2">
              <li className="flex gap-2.5">
                <Dot hollow />
                Code
              </li>
            </ul>
          </div>
        </div>
      </div>
    </figure>
  )
}

function Item({ i, hollow, children }: { i: number; hollow?: boolean; children: ReactNode }) {
  return (
    <div className="scroll-scope-item flex gap-2.5" style={order(i)}>
      <Dot hollow={hollow} />
      <span>{children}</span>
    </div>
  )
}

function Dot({ hollow = false }: { hollow?: boolean }) {
  return (
    <span
      aria-hidden
      className={cx(
        "mt-[7px] ml-[5px] size-1.5 shrink-0 rounded-full",
        hollow ? "border border-kind-mark" : "bg-kind-mark",
      )}
    />
  )
}
