const base = '/api'
const post = async (path, body) => {
  const r = await fetch(`${base}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`)
  return r.json()
}
export const publish = (name, template) => post('/prompts', { name, template })
export const render = (name, variables) => post('/render', { name, variables })
export async function versions(name) {
  const r = await fetch(`${base}/prompts/${encodeURIComponent(name)}`)
  return r.ok ? r.json() : { versions: [] }
}
