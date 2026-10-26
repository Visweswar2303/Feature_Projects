const base = '/api'
export async function run(train, ev, opts = {}) {
  const r = await fetch(`${base}/run`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ train, eval: ev, ...opts }),
  })
  if (!r.ok) throw new Error(`run failed: ${r.status}`)
  return r.json()
}
