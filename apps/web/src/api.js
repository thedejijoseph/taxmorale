import { useEffect, useState } from 'react'

// Same-origin by design: one uvicorn process serves both this app and the API,
// so a bare path is correct in production and the dev proxy handles it locally.
const BASE = '/api/v1'

export async function get(path) {
  const res = await fetch(`${BASE}${path}`)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} — ${BASE}${path}`)
  return res.json()
}

export async function post(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} — ${BASE}${path}`)
  return res.json()
}

/** Fetch on mount, exposing the loading and error states rather than hiding them. */
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: null, loading: true })

  useEffect(() => {
    let cancelled = false
    setState({ data: null, error: null, loading: true })
    get(path)
      .then((data) => !cancelled && setState({ data, error: null, loading: false }))
      .catch((error) => !cancelled && setState({ data: null, error, loading: false }))
    return () => { cancelled = true }
  }, [path])

  return state
}
