const base = '/api'
export async function assist(message, confirm = false) {
  const r = await fetch(`${base}/assist`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ message, confirm }),
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`assist failed: ${r.status}`)
  return r.json()
}
export async function health() { return (await fetch(`${base}/health`)).json() }
