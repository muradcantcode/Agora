import { esc as h } from './core.js'
import {
  btn,
  glyph,
  badge,
  names,
  getAgent,
  stages,
  modes,
  status,
  renderMarkdown,
  elapsed,
  when,
  teamLabel,
  options,
  agentOptions,
} from './ui.js'

export const jobs = (r) => r.stages.flatMap((s) => s.jobs)
const author = (r, j) => getAgent(r.config, j.agent)
const model = (r, j) => j.model || author(r, j).model || j.default_model || 'Provider default'
const contentCache = new Map()
function answer(j) {
  if (j.status === 'running') return `<div class="stream">${h(j.text)}</div>`
  if (!j.text) return ''
  if (contentCache.get(j.id)?.text === j.text) return contentCache.get(j.id).html
  if (contentCache.size > 80) contentCache.clear()
  let html
  try {
    html = renderMarkdown(j.text)
  } catch {
    html = `<div class="stream">${h(j.text)}</div>`
  }
  contentCache.set(j.id, { text: j.text, html })
  return html
}
function scoreTable(r, j) {
  if (!j.scores?.length) return answer(j)
  const keys = Object.keys(r.config.criteria)
  return `<table><thead><tr><th>Answer</th>${keys.map((k) => `<th>${h(k)}</th>`).join('')}</tr></thead><tbody>${j.scores.map((s) => `<tr><td>${h(s.answer)}</td>${keys.map((k) => `<td>${h(s.scores[k])}</td>`).join('')}</tr><tr><td colspan="${keys.length + 1}">${h(s.reason)}</td></tr>`).join('')}</tbody></table><details><summary>Original scoring output</summary>${answer(j)}</details>`
}
function card(r, s, j) {
  const a = author(r, j),
    live = r.status === 'running',
    done = j.status === 'done'
  const retry = !live && ['failed', 'interrupted', 'canceled'].includes(j.status)
  const label =
    r.config.anonymous &&
    (r.stages.some((s) => s.kind === 'critique') || !['parallel', 'auto'].includes(r.mode))
      ? r.labels[j.agent]
      : ''
  return `<article id="j-${j.id}" class="response ${j.excluded ? 'excluded' : ''}">
  <div class="cardHead">${badge(a.provider)}<div class="who"><b>${h(names[a.provider] || a.provider)}</b>
    <small title="${h(model(r, j))}">${h(model(r, j))}</small></div>
    <span class="grow"></span>${status(j.status)}
    ${j.status === 'running' || (live && j.status === 'waiting' && r.stages[r.current] === s) ? btn('cancel', 'square', '', j.id, 'danger', 'Cancel advisor') : ''}
  </div>
  ${label || a.role || (j.effective_role && j.effective_role !== 'Independent advisor') ? `<div class="role">${h([label, a.role || j.effective_role].filter(Boolean).join(' · '))}</div>` : ''}
  <div class="prose">${s.kind === 'score' ? scoreTable(r, j) : answer(j)}${j.status === 'running' && !j.text ? '<div class="thinking"><i></i><i></i><i></i></div>' : ''}</div>
  ${j.error ? `<p class="notice">${h(j.error)}</p>` : ''}
  ${j.artifact ? `<details><summary>Working copy & checks</summary><p>${h(j.artifact)}</p><pre>${h(j.checks.join('\n'))}</pre><pre>${h(j.diff)}</pre></details>` : ''}
  <div class="cardFoot">
   ${j.started ? `<small ${live && j.status === 'running' ? `data-time="${j.started}"` : ''}>${elapsed(j.duration ?? Date.now() / 1000 - j.started)}</small>` : ''}
   ${j.excluded ? '<small>Excluded</small>' : ''}<span class="grow"></span>
   ${retry ? btn('retry', 'rotate-ccw', 'Retry', j.id, 'subtle') : ''}
   ${j.recommendation ? btn('recommend', 'arrow-right', 'Use recommendation', j.id, 'subtle') : ''}
   ${done && !live ? btn('follow', 'message-circle', '', j.id, '', 'Ask this advisor') + btn('exclude', j.excluded ? 'eye' : 'eye-off', '', j.id, '', j.excluded ? 'Restore to synthesis' : 'Exclude this response from future synthesis') : ''}
   ${j.request ? btn('inspect', 'scan-text', '', j.id, '', 'Inspect exact request and metadata') : ''}
   ${j.text ? btn('copy', 'copy', '', j.id, '', 'Copy response') : ''}
  </div></article>`
}
function graph(r) {
  const w = 198,
    H = 76,
    pad = 30,
    nodes = new Map()
  const width = r.stages.length * w + 20,
    height = Math.max(...r.stages.map((s) => s.jobs.length)) * H + 60
  r.stages.forEach((s, i) =>
    s.jobs.forEach((j, k) =>
      nodes.set(j.id, { j, x: i * w + 12, y: pad + (height - pad - s.jobs.length * H) / 2 + k * H }),
    ),
  )
  let lines = '',
    items = ''
  for (const { j, x, y } of nodes.values()) {
    for (const key of j.inputs) {
      const from = nodes.get(key)
      if (!from) continue
      const x0 = from.x + 131,
        y0 = from.y + 23
      lines += `<path d="M${x0} ${y0} C${x0 + 36} ${y0},${x - 38} ${y + 23},${x - 4} ${y + 23}" data-edge="${j.id}" marker-end="url(#arr)"/>`
    }
    items += `<g class="node ${j.status}" data-action="inspect" data-id="${j.id}" tabindex="0" role="button" transform="translate(${x},${y})"><rect rx="11" width="131" height="46"/><text x="12" y="19">${h(names[author(r, j).provider])} ${r.config.agents.indexOf(author(r, j)) + 1}</text><text x="12" y="35" class="tiny">${j.status}</text></g>`
  }
  return `<p class="muted">Arrows show material actually passed between calls. Select a node to inspect its inputs.</p>
 <div class="graph"><svg width="${width}" height="${height}"><defs><marker id="arr" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0 L6 3 L0 6Z" fill="currentColor"/></marker></defs>
 ${r.stages.map((s, i) => `<text x="${i * w + 15}" y="20">${i + 1} · ${stages[s.kind]}</text>`).join('')}<g class="edges">${lines}</g>${items}</svg></div>`
}
function special(r, view) {
  switch (view) {
    case 'flow':
      return graph(r)
    case 'timeline':
      return r.stages
        .map(
          (s, i) =>
            `<div class="timeline"><b>${i + 1} · ${stages[s.kind]}</b>${s.jobs.map((j) => btn('inspect', null, badge(author(r, j).provider) + h(names[author(r, j).provider]) + `<span class="grow"></span><small>${j.started ? when(j.started) : ''} ${j.duration != null ? ' · ' + elapsed(j.duration) : ''}</small>` + status(j.status), j.id)).join('')}</div>`,
        )
        .join('')
    case 'disagreements': {
      const result = r.stages.findLast((s) => s.kind === 'synthesis' && s.jobs[0].status === 'done')
        ?.jobs[0]?.text
      const match = result?.match(
        /(?:^|\n)#{1,4}\s*(?:Unresolved )?Disagreements[^\n]*\n([\s\S]*?)(?=\n#{1,3}\s|$)/i,
      )
      return match
        ? `<article class="response prose">${renderMarkdown(match[1])}</article>`
        : '<p class="muted">There is no separately labeled disagreement section. Review critiques and the chair’s full response.</p>'
    }
    case 'sources':
      return (
        r.sources
          .map(
            (s) =>
              `<details><summary>${h(s.name)} · ${h(s.kind)}</summary><small>Shared directly with ${h(s.recipients.map((id) => teamLabel(getAgent(r.config, id))).join(', '))}</small><pre>${h(s.body)}</pre></details>`,
          )
          .join('') +
          (r.snapshot
            ? `<details><summary>Selected workspace files</summary><pre>${h(JSON.stringify(r.snapshot, null, 2))}</pre></details>`
            : '') || '<p class="muted">No sources were attached to this turn.</p>'
      )
    case 'logs':
      return (
        `<pre>${h(r.logs.map(([t, msg, id]) => when(t) + '  ' + (typeof msg === 'string' ? msg : JSON.stringify(msg)) + ' ' + (id || '')).join('\n'))}</pre>` +
        jobs(r)
          .map(
            (j) =>
              `<details><summary>${h(names[author(r, j).provider])} · ${h(j.status)} ${h(j.error)}</summary><pre>${h(JSON.stringify({ provider: j.provider, model: model(r, j), version: j.version, started: j.started, ended: j.ended, duration: j.duration, usage: j.usage, inputs: j.inputs, attempts: j.attempts.length }, null, 2))}</pre></details>`,
          )
          .join('')
      )
  }
}
export function display(r, lib, view, stack) {
  const live = r.status === 'running',
    complete = r.status === 'completed',
    js = jobs(r),
    cur = r.current || 0
  const isExtra = typeof view === 'string'
  const visible = view ?? (live ? cur : complete ? r.stages.length - 1 : cur)
  const s = r.stages[visible],
    many = s?.jobs.length > 1,
    passed = js.filter((j) => ['done', 'skipped'].includes(j.status)).length
  const calls = js.filter((j) => ['failed', 'canceled', 'interrupted', 'waiting'].includes(j.status)).length
  const groups = {
    flow: 'Workflow',
    timeline: 'Timeline',
    sources: 'Sources',
    disagreements: 'Disagreements',
    logs: 'Logs',
  }
  const tabs = r.stages
    .map((stage, i) =>
      btn(
        'stage',
        null,
        `<i class="step ${stage.jobs.every((j) => ['done', 'skipped'].includes(j.status)) ? 'done' : stage.jobs.some((j) => j.status === 'running') ? 'running' : ''}"></i>${stages[stage.kind]}${stage.round > 1 ? ' ' + stage.round : ''}`,
        i,
        visible === i ? 'active' : '',
      ),
    )
    .join('')
  return `<div class="run">
  <div class="runHead"><span class="modeTag">${glyph(modes[r.mode][0])}${h(lib.modes[r.mode])}</span>${status(r.status)}<span class="grow"></span>
   <small>${r.calls} / ${r.config.budget} calls</small>${btn('compare', 'git-compare-arrows', '', r.id, '', 'Compare or repeat this prompt')}${btn('export', 'download', '', r.id, '', 'Export')}</div>
  <div class="question">${h(r.prompt)}</div>
  <div class="progress"><div style="width:${(passed / js.length) * 100}%"></div></div>
  <div class="tabs">${tabs}<span class="grow"></span>${many ? btn('layout', stack ? 'columns-2' : 'list', '', '', '', stack ? 'Side by side' : 'Unified view') : ''}
  ${btn('views', 'workflow', isExtra ? groups[view] : 'More', '', '', 'Workflow, sources and logs')}</div>
  ${isExtra ? special(r, view) : `<div class="cards ${stack ? 'stack' : ''}" style="--count:${Math.min(s.jobs.length, 3)}">${s.jobs.map((j) => card(r, s, j)).join('')}</div>`}
  ${
    !live
      ? `<div class="actions">
    ${
      complete
        ? btn('synthesize', 'combine', 'New synthesis', '', 'subtle') +
          (r.config.agents.filter((a) => a.participant).length > 1
            ? btn('critique', 'scan-text', 'Peer critique', '', 'subtle') +
              btn('round', 'messages-square', 'Debate round', '', 'subtle')
            : '')
        : btn('resume', 'play', 'Resume · up to ' + calls + ' calls', '', 'primary') +
          btn('continue', 'arrow-right', 'Skip unsuccessful calls', '', 'subtle')
    }
    ${btn('adjust', 'sliders-horizontal', 'Chair & budget', '', '', 'Run actions')}
  </div>`
      : ''
  }
 </div>`
}
