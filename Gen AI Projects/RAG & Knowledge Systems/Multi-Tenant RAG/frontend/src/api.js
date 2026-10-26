const base = '/api'
const post = async (path, apiKey, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'X-API-Key': apiKey },
    body: JSON.stringify(body),
  })
  if (r.status === 401) return { error: 'invalid API key (401)' }
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (r.status === 429) return { error: 'rate limited (429)' }
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const ingest = (apiKey, title, content) => post('/ingest', apiKey, { title, content })
export const query = (apiKey, question) => post('/query', apiKey, { question })
