const base = '/api'
const post = async (path, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const ingest = (title, content) => post('/ingest', { title, content })
export const newSession = () => post('/session')
export const chat = (session_id, message) => post('/chat', { session_id, message })
