import icons from './vendor/icons.js'
import { esc as h, $ } from './core.js'
export const names = { codex: 'Codex', claude: 'Claude Code', agy: 'Antigravity' }
export const glyph = (name, size = 17) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${icons[name] || icons['circle-dot']}</svg>`
export const btn = (act, icon, text = '', id = '', cls = '', title = '') =>
  `<button type="button" class="${cls} ${!text ? 'icon' : ''}" data-action="${act}" data-id="${h(id)}" ${title ? `title="${h(title)}" aria-label="${h(title)}"` : ''}>${icon ? glyph(icon) : ''}${text}</button>`
export const badge = (id) =>
  `<span class="provider ${h(id)}">${glyph({ codex: 'hexagon', claude: 'sun', agy: 'sparkles' }[id], 15)}</span>`
export const field = (title, body, note = '') =>
  `<label class="field"><span>${h(title)}</span>${body}${note ? `<small>${h(note)}</small>` : ''}</label>`
export const text = (key, value = '', placeholder = '', type = 'text', extra = '') =>
  `<input type="${type}" name="${key}" value="${h(value)}" placeholder="${h(placeholder)}" ${extra}>`
export const area = (key, value = '', placeholder = '') =>
  `<textarea name="${key}" rows="3" placeholder="${h(placeholder)}">${h(value)}</textarea>`
export const check = (key, label, value, extra = '') =>
  `<label class="check"><input type="checkbox" name="${key}" ${value ? 'checked' : ''} ${extra}>${h(label)}</label>`
export const options = (list, current) =>
  Object.entries(list)
    .map(([v, n]) => `<option value="${h(v)}" ${current === v ? 'selected' : ''}>${h(n)}</option>`)
    .join('')
export const select = (key, list, current, extra = '') =>
  `<select name="${key}" ${extra}>${options(list, current)}</select>`
export const when = (t) =>
  new Date(t * 1000).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
export const elapsed = (t) =>
  t < 60 ? Math.max(0, Math.floor(t)) + 's' : Math.floor(t / 60) + 'm ' + Math.floor(t % 60) + 's'
export const modes = {
  parallel: ['columns-2', 'Independent answers, side by side.'],
  council: ['landmark', 'Independent answers, blind critiques, weighted scores and a chair’s report.'],
  debate: ['scale', 'Develop positions, challenge assumptions and respond to criticisms.'],
  delegate: ['git-branch', 'Divide the task, request input, combine artifacts and review.'],
  academic: ['book-open', 'Independent manuscript reviews and an editorial report.'],
  brainstorm: ['lightbulb', 'Explore, group and evaluate ideas using your criteria.'],
  coding: ['code-xml', 'Plan, implement, review, debug and verify in isolation.'],
  meta: ['layers', 'Compare sources, previous responses and your own writing.'],
  theory: ['brain-circuit', 'Build and evaluate theories, mechanisms and predictions.'],
  auto: ['wand-sparkles', 'Recommend a workflow from the prompt. Override it at any time.'],
}
export const stages = {
  answer: 'Responses',
  position: 'Positions',
  critique: 'Critiques',
  score: 'Rankings',
  rebuttal: 'Rebuttals',
  synthesis: 'Synthesis',
  proposal: 'Proposals',
  components: 'Components',
  evaluate: 'Evaluation',
  manuscript: 'Reviews',
  ideas: 'Ideas',
  cluster: 'Clusters',
  rank: 'Rankings',
  compare: 'Comparisons',
  divide: 'Assignments',
  work: 'Artifacts',
  exchange: 'Requests',
  combine: 'Combined draft',
  review: 'Reviews',
  architecture: 'Architecture',
  implement: 'Implementations',
  debug: 'Revisions',
  verify: 'Verification',
  classify: 'Recommendation',
}
export function teamLabel(a) {
  return names[a.provider] + (a.model ? ' · ' + a.model : '') + (a.role ? ' · ' + a.role : '')
}
export const getAgent = (c, id) => c.agents.find((a) => a.id === id)
export const agentOptions = (c) =>
  Object.fromEntries(c.agents.map((a, i) => [a.id, `${i + 1}. ${teamLabel(a)}`]))
export const status = (s) => `<span class="status ${s}"><i></i>${h(s === 'done' ? 'completed' : s)}</span>`
export function renderMarkdown(body) {
  // Hold math spans out of Markdown's escape and emphasis rules.
  const parts = [],
    prefix = 'AGORAMATH' + crypto.randomUUID().replaceAll('-', '') + 'X'
  const prepared = body.replace(
    /```[\s\S]*?```|`[^`\n]+`|\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\(.+?\\\)|\$(?!\s)[^$\n]*?[^\s\\]\$/g,
    (x) => {
      if (x.startsWith('`')) return x
      parts.push(x)
      return prefix + (parts.length - 1) + 'Z'
    },
  )
  const el = document.createElement('div')
  el.innerHTML = DOMPurify.sanitize(marked.parse(prepared, { gfm: true }), {
    ALLOWED_TAGS:
      'a blockquote br code del details em h1 h2 h3 h4 h5 h6 hr i li ol p pre s strong sub sup summary table tbody td th thead tr ul'.split(
        ' ',
      ),
    ALLOWED_ATTR: ['href', 'title', 'class', 'start'],
    ALLOW_DATA_ATTR: false,
    ALLOW_ARIA_ATTR: false,
  })
  el.querySelectorAll('a').forEach((a) => {
    if (!/^https?:\/\//i.test(a.getAttribute('href') || '')) a.removeAttribute('href')
    a.target = '_blank'
    a.rel = 'noopener noreferrer'
  })
  el.querySelectorAll('[class]').forEach((n) => {
    if (n.tagName !== 'CODE' || !/^language-[\w+-]{1,32}$/.test(n.className)) n.removeAttribute('class')
  })
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT)
  while (walker.nextNode())
    walker.currentNode.nodeValue = walker.currentNode.nodeValue.replace(
      new RegExp(prefix + '(\\d+)Z', 'g'),
      (_, i) => parts[i],
    )
  el.querySelectorAll('pre code').forEach((code) => {
    if (code.textContent.length < 40000 && code.className && hljs.getLanguage(code.className.slice(9)))
      hljs.highlightElement(code)
    code.parentElement.insertAdjacentHTML(
      'beforeend',
      btn('copycode', 'copy', '', '', 'quiet', 'Copy code'),
    )
  })
  if (window.renderMathInElement)
    renderMathInElement(el, {
      throwOnError: false,
      trust: false,
      maxSize: 10,
      maxExpand: 500,
      strict: 'ignore',
      delimiters: [
        { left: '$$', right: '$$', display: true },
        { left: '\\[', right: '\\]', display: true },
        { left: '\\(', right: '\\)', display: false },
        { left: '$', right: '$', display: false },
      ],
    })
  return el.innerHTML
}
export function show(title, body, wide = false) {
  $('#sheet').innerHTML =
    `<div class="sheetHead"><h2>${h(title)}</h2>${btn('close', 'x', '', '', '', 'Close')}</div><div class="sheetBody">${body}</div>`
  $('#modal').classList.toggle('wide', wide)
  if (!$('#modal').open) $('#modal').showModal()
  $('.sheetBody').scrollTop = 0
}
let timeout
export function toast(msg) {
  clearTimeout(timeout)
  $('#toast').hidden = false
  $('#toast').textContent = msg
  if ($('#modal').open) $('#modal').append($('#toast'))
  else document.body.append($('#toast'))
  timeout = setTimeout(() => ($('#toast').hidden = true), 4600)
}
export const footer = (action, title, extra = '', id = '') =>
  `<footer>${extra}<span class="grow"></span>${btn(action, null, h(title), id, 'primary')}</footer>`
