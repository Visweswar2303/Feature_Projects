const base = '/api'

export async function indexDocs(documents) {
  const r = await fetch(`${base}/index`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ documents }),
  })
  if (!r.ok) throw new Error(`index failed: ${r.status}`)
  return r.json()
}

export async function search(payload) {
  const r = await fetch(`${base}/search`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload),
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`search failed: ${r.status}`)
  return r.json()
}

export async function compare(payload) {
  const r = await fetch(`${base}/compare`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload),
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`compare failed: ${r.status}`)
  return r.json()
}
