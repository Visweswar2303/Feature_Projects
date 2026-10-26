const base = '/api'
export async function ask(question) {
  const r = await fetch(`${base}/ask`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ question }),
  })
  if (r.status === 422) return { guardrail: (await r.json()).detail }
  if (!r.ok) throw new Error(`ask failed: ${r.status}`)
  return r.json()
}
export async function schema() { return (await fetch(`${base}/schema`)).json() }
