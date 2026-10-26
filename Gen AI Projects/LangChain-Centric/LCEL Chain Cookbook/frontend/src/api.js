const base = '/api'
export async function run(recipe, input) {
  const r = await fetch(`${base}/run`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ recipe, input }),
  })
  if (!r.ok) { const d = await r.json().catch(() => ({})); return { error: d.detail || r.status } }
  return r.json()
}
export async function health() { return (await fetch(`${base}/health`)).json() }
