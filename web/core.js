export const $ = (s) => document.querySelector(s)
export const esc = (v) =>
  String(v ?? '').replace(
    /[<>"'&]/g,
    (c) => ({ '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;', '&': '&amp;' })[c],
  )
export async function api(path, data) {
  const init =
    data === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'X-Agora': '1', 'Content-Type': 'application/json' },
          body: JSON.stringify(data),
        }
  const r = await fetch('/api/' + path, init)
  if (!r.ok) throw Error((await r.json()).error || 'Local request failed')
  return r.json()
}
export async function unlock() {
  const key = location.hash.slice(1)
  if (!key) return
  history.replaceState(null, '', '/')
  const r = await fetch('/api/unlock', { method: 'POST', headers: { 'X-Agora': '1' }, body: key })
  if (!r.ok) throw Error('Use Agora.app to open your private workspace.')
}
export function watch(id, update) {
  const channel = new EventSource('/api/events/' + id)
  let run
  channel.onmessage = (e) => {
    const packet = JSON.parse(e.data)
    if (packet.changes) {
      for (const j of run.stages.flatMap((s) => s.jobs)) {
        const delta = packet.changes[j.id]
        if (delta) {
          j.text = (delta.append ? j.text : '') + delta.text
          j.model = delta.model
        }
      }
    } else run = packet
    if (run.status !== 'running') channel.close()
    update(run)
  }
  return channel
}
export const initial = () => ({
  agents: ['codex', 'claude', 'agy'].map((provider, i) => ({
    id: 'a' + i,
    provider,
    model: '',
    effort: '',
    role: '',
    participant: true,
  })),
  chair: 'a0',
  mode: 'parallel',
  synthesis: false,
  rounds: 1,
  timeout: 300,
  concurrent: 3,
  budget: 24,
  anonymous: true,
  share: true,
  topology: 'all',
  length: 'standard',
  criteria: { Soundness: 4, Evidence: 3, Clarity: 2 },
})
