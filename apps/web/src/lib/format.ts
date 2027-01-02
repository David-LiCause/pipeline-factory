// How the pages write costs, dates and sentences.

/** Small costs need more than cents: $0.0042. One that's too small to show isn't $0. */
export function dollars(value: number): string {
  if (value > 0 && value < 0.0001) return "under $0.0001"
  return `$${value.toFixed(value !== 0 && value < 1 ? 4 : 2)}`
}

/** In the reader's own time zone: "Jan 2, 2027, 4:19 AM". */
export function dateTime(value: string): string {
  return new Date(value).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })
}

export function capitalized(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
