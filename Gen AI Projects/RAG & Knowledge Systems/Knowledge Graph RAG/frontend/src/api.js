const base = '/api'
const post = async (path, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const ingest = (text, access_level = 1) => post('/ingest', { text, access_level })
export const ask = (question, access_level_max = 5) => post('/ask', { question, access_level_max })
