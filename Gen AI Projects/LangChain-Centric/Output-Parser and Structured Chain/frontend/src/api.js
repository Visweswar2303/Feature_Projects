const base = '/api'
export async function schemas() { return (await fetch(`${base}/schemas`)).json() }
export async function extract(text, schema_name) {
  const r = await fetch(`${base}/extract`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ text, schema_name }),
  })
  if (!r.ok) { const d = await r.json().catch(() => ({})); return { error: d.detail || r.status } }
  return r.json()
}
