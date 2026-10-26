const base = '/api'
const post = async (path, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const mine = (query, positive, corpus) => post('/mine', { query, positive, corpus })
export const evaluate = (queries, corpus) => post('/evaluate', { queries, corpus })
