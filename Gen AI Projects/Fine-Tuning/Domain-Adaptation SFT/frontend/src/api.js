const base = '/api'
const post = async (path, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const run = (train, domain, freshness_sensitive) => post('/run', { train, domain, freshness_sensitive })
export const ask = (question, domain) => post('/ask', { question, domain })
