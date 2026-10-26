const base = '/api'
export async function run(pairs, beta) {
  const r = await fetch(`${base}/run`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ pairs, beta }),
  })
  if (!r.ok) throw new Error(`run failed: ${r.status}`)
  return r.json()
}
