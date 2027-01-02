// How the pages write costs, times and sentences.

/** Small costs need more than cents: $0.0042. */
export function dollars(value: number): string {
  return `$${value.toFixed(value !== 0 && value < 1 ? 4 : 2)}`
}

export function seconds(value: number): string {
  return value < 60 ? `${value.toFixed(1)}\u00a0s` : `${Math.floor(value / 60)}\u00a0min ${Math.round(value % 60)}\u00a0s`
}

export function capitalized(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
