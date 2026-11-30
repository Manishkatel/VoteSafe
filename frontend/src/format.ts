export function when(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
  })
}

export function relative(iso: string): string {
  const diff = new Date(iso).getTime() - Date.now()
  const abs = Math.abs(diff)
  const units: [number, string][] = [[86400000, 'day'], [3600000, 'hour'], [60000, 'minute']]
  for (const [ms, name] of units) {
    if (abs >= ms) {
      const n = Math.round(abs / ms)
      const s = `${n} ${name}${n === 1 ? '' : 's'}`
      return diff > 0 ? `in ${s}` : `${s} ago`
    }
  }
  return diff > 0 ? 'in a moment' : 'just now'
}

// <input type="datetime-local"> works in local time without a zone.
export function toLocalInput(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}
export function fromLocalInput(v: string): string {
  return new Date(v).toISOString()
}
