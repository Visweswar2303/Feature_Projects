/* Minimal API client for the Enterprise Doc Q&A backend. */
const base = '/api'

export async function ingest(doc) {
  const r = await fetch(`${base}/ingest`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(doc),
  })
  if (!r.ok) throw new Error(`ingest failed: ${r.status}`)
  return r.json()
}

export async function query(payload) {
  const r = await fetch(`${base}/query`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload),
  })
  if (r.status === 422) {
    const d = await r.json().catch(() => ({}))
    return { guardrail: d.detail || 'input rejected by guardrail' }
  }
  if (!r.ok) throw new Error(`query failed: ${r.status}`)
  return r.json()
}
