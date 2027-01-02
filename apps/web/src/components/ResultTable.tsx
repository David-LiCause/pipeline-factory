// The table of the test tabs: one row per result, with its name and what it means, then the result in
// large figures.

import type { ReactNode } from "react"

export interface Result {
  label: string
  about: string
  value: ReactNode // null if there's nothing to show
  none?: string // what to say then
  detail?: ReactNode
}

export function ResultTable({ rows }: { rows: Result[] }) {
  return (
    <table aria-labelledby="results-title" className="w-full max-w-2xl border-collapse text-left text-detail tabular-nums">
      <tbody>
        {rows.map(({ label, about, value, none, detail }) => (
          <tr key={label} className="align-top">
            <th scope="row" className="border-b border-rule py-3 pr-4 font-normal sm:pr-6">
              <span className="block font-medium">{label}</span>
              <span className="block text-quiet">{about}</span>
            </th>
            <td className="border-b border-rule py-3 text-right whitespace-nowrap">
              {value === null ? <span className="text-quiet">{none}</span> : (
                <>
                  <span className="block text-xl/6 font-medium">{value}</span>
                  {detail && <span className="mt-0.5 block">{detail}</span>}
                </>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
