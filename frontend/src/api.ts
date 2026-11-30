// Thin fetch wrapper. Security notes:
// - credentials are same-origin cookies (HttpOnly session cookie, never readable by JS)
// - every unsafe request echoes the CSRF cookie in the X-CSRFToken header
// - nothing sensitive is stored in localStorage
export class ApiError extends Error {
  status: number
  data: Record<string, unknown>
  constructor(status: number, data: Record<string, unknown>) {
    super(ApiError.describe(data, status))
    this.status = status
    this.data = data
  }
  static describe(data: Record<string, unknown>, status: number): string {
    if (typeof data.detail === 'string') return data.detail
    for (const [key, value] of Object.entries(data)) {
      const first = Array.isArray(value) ? value[0] : value
      if (typeof first === 'string') {
        return key === 'non_field_errors' ? first : `${key.replace(/_/g, ' ')}: ${first}`
      }
      if (first && typeof first === 'object') {
        const inner = Object.values(first as Record<string, unknown>)[0]
        if (Array.isArray(inner) && typeof inner[0] === 'string') return `${key}: ${inner[0]}`
      }
    }
    return status === 429 ? 'Too many requests. Slow down and try again.' : 'Request failed.'
  }
  field(name: string): string | undefined {
    const v = this.data[name]
    if (Array.isArray(v) && typeof v[0] === 'string') return v[0]
    if (typeof v === 'string') return v
    return undefined
  }
}

function cookie(name: string): string {
  const match = document.cookie.split('; ').find((c) => c.startsWith(name + '='))
  return match ? decodeURIComponent(match.split('=')[1]) : ''
}

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE'

export async function api<T = unknown>(path: string, method: Method = 'GET', body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (method !== 'GET') {
    headers['Content-Type'] = 'application/json'
    headers['X-CSRFToken'] = cookie('vs_csrftoken')
  }
  const res = await fetch('/api' + path, {
    method,
    headers,
    credentials: 'same-origin',
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(res.status, data)
  return data as T
}

export const get = <T,>(p: string) => api<T>(p)
export const post = <T,>(p: string, body?: unknown) => api<T>(p, 'POST', body ?? {})
export const patch = <T,>(p: string, body: unknown) => api<T>(p, 'PATCH', body)
export const del = (p: string) => api<void>(p, 'DELETE')

export function errorText(e: unknown): string {
  return e instanceof Error ? e.message : 'Something went wrong.'
}
