const base = '/api'
const post = async (path, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const ingest = (path, source) => post('/ingest', { path, source })
export const ask = question => post('/ask', { question })
export async function symbol(name) {
  const r = await fetch(`${base}/symbol/${encodeURIComponent(name)}`)
  if (r.status === 404) return { error: `symbol '${name}' not found` }
  if (!r.ok) throw new Error(`symbol failed: ${r.status}`)
  return r.json()
}
