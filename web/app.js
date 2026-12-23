import { $, esc as h, api, watch, unlock, initial } from './core.js'
import {
  show,
  btn,
  glyph,
  badge,
  names,
  getAgent,
  field,
  text,
  area,
  check,
  select,
  footer,
  teamLabel,
  agentOptions,
  modes,
  status,
  when,
  elapsed,
  stages,
  toast,
  renderMarkdown,
} from './ui.js'
import { display, jobs } from './results.js'
import {
  modePanel,
  agentPanel,
  changeEfforts,
  advancedPanel,
  projectPanel,
  settingsPanel,
  sourcePanel,
} from './panels.js'

let lib,
  providers = [],
  project = 'inbox',
  chat = null,
  c = initial(),
  sources = [],
  stream,
  view = null,
  stack = false
let planTimer,
  searchTimer,
  searchMatches = null,
  liveTimer,
  preview,
  posting = false,
  actionOpts = {},
  opened = null
const prompt = $('#prompt'),
  dialog = $('#modal'),
  scroller = $('#scroll')
const proj = () => lib.projects.find((p) => p.id === project)
const run = () => chat?.runs.at(-1)
const live = () => run()?.status === 'running'
const get = (k) => dialog.querySelector('[name="' + k + '"]')
const val = (k) => get(k)?.value.trim() || ''
const checked = (k) => !!get(k)?.checked
const close = () => dialog.close()
const error = (e) => toast(e.message || 'Unable to complete that action.')
const system = matchMedia('(prefers-color-scheme: dark)')
const narrow = matchMedia('(max-width: 760px)')
const theme = (t) => {
  const dark = t === 'dark' || ((t || 'system') === 'system' && system.matches)
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  $('#codeTheme').href = '/static/vendor/' + (dark ? 'dark' : 'light') + '.css'
}
system.onchange = () => theme(lib.settings.theme)
function resetConfig(config) {
  const cfg = structuredClone(config || initial())
  Object.assign(cfg, { writes: false, tests: false, tools: false, files: [] })
  return cfg
}
function defaults() {
  return resetConfig(proj().defaults || lib.settings.defaults)
}
async function reload() {
  lib = await api('library')
  if (!proj()) project = 'inbox'
  sidebar()
}
function sidebar() {
  $('#collapse').innerHTML = btn('sidebar', 'panel-left-close', '', '', '', 'Collapse sidebar')
  if (!$('#search')) {
    $('#primary').innerHTML =
      btn('new', 'square-pen', 'New conversation <kbd>⌘ ⇧ O</kbd>', '', 'newChat') +
      `<label class="search">${glyph('search')}<input id="search" type="search" placeholder="Search chats" aria-label="Search conversations" autocomplete="off"><kbd>⌘ K</kbd></label>`
    $('#search').oninput = (e) => {
      const term = e.target.value
      clearTimeout(searchTimer)
      searchTimer = setTimeout(async () => {
        try {
          const matches = term ? await api('search?q=' + encodeURIComponent(term)) : null
          if ($('#search').value === term) {
            searchMatches = matches
            sidebar()
          }
        } catch (e) {
          error(e)
        }
      }, 180)
    }
  }
  const list = lib.conversations.filter((x) =>
    searchMatches ? searchMatches.includes(x.id) : x.project === project,
  )
  $('#library').innerHTML =
    `<div class="sectionLabel">Projects ${btn('createProject', 'plus', '', '', '', 'New project')}</div>
  ${lib.projects.map((p) => `<div class="navrow ${p.id === project ? 'selected' : ''}">${btn('project', 'folder', `<span>${h(p.name)}</span>`, p.id, '', p.name)}${btn('editProject', 'ellipsis', '', p.id, '', 'Project settings')}</div>`).join('')}
  <div class="sectionLabel">${searchMatches ? 'Search results' : 'Recent'}</div>
  ${list.map((x) => `<div class="navrow ${x.id === chat?.id ? 'selected' : ''}">${btn('open', lib.active[x.id] ? 'loader-circle' : null, `<span>${h(x.title)}</span>`, x.id, '', x.title)}${btn('chatMenu', 'ellipsis', '', x.id, '', 'Conversation actions')}</div>`).join('') || `<div class="empty">${searchMatches ? 'No matching conversations' : 'Your conversations will appear here.'}</div>`}`
  $('#sidebarFoot').innerHTML =
    btn('sources', 'library', 'Project library') + btn('settings', 'settings', 'Settings <kbd>⌘ ,</kbd>')
  top()
}
function top() {
  const connected = providers.filter((p) => p.auth === 'connected').length
  $('#top').innerHTML =
    `${btn('sidebar', 'panel-left', '', '', 'expand', 'Show sidebar')}${btn('editProject', 'folder', h(proj().name), project, 'breadcrumb', 'Project settings')}
 ${chat ? `<span class="slash">/</span><button class="crumb" data-action="chatMenu" data-id="${chat.id}">${h(chat.title)}</button>` : ''}<span class="grow"></span>
 ${btn('settings', null, `<i class="dot ${connected === 3 ? 'green' : ''}"></i>${providers.length ? connected + ' connected' : 'Connecting…'}`, '', 'health', 'Provider settings')}
 ${btn('theme', document.documentElement.dataset.theme === 'dark' ? 'sun' : 'moon', '', '', '', 'Toggle appearance')}`
}
function compose() {
  document.body.classList.toggle('hasChat', !!chat)
  $('#toolbar').innerHTML =
    btn('sources', 'paperclip', '', '', '', 'Attach sources') +
    `<i class="separator"></i>` +
    btn('modes', modes[c.mode][0], h(lib.modes[c.mode]) + glyph('chevron-down', 14), '', 'modePick') +
    btn('advanced', 'sliders-horizontal', '', '', '', 'Workflow settings') +
    `<span class="grow"></span><small id="estimate"></small>` +
    (live()
      ? btn('stop', 'square', '', '', 'send stop', 'Stop workflow')
      : btn('submit', 'arrow-up', '', '', 'send', 'Send message'))
  $('#team').innerHTML = `<small>Advisors</small>${c.agents
    .map((a, i) =>
      btn(
        'agent',
        null,
        badge(a.provider) +
          `<span>${h(a.model || names[a.provider])}</span>${(c.synthesis || c.mode !== 'parallel') && c.chair === a.id ? glyph('crown', 13) : glyph('chevron-down', 12)}`,
        a.id,
        'agent ' + (providers.find((p) => p.id === a.provider && p.auth !== 'connected') ? 'offline' : ''),
        teamLabel(a),
      ),
    )
    .join('')}
 ${c.agents.length < 8 ? btn('addAgent', 'plus', '', '', '', 'Add advisor') : ''}
 ${c.mode !== 'parallel' || c.synthesis ? btn('chair', 'crown', 'Chair', '', 'chairPick') : ''}`
  $('#attached').innerHTML =
    sources
      .map((x, i) =>
        btn(
          'detach',
          x.kind === 'conversation' ? 'messages-square' : 'file-text',
          `<span>${h(x.kind === 'answer' ? 'Selected answer' : x.kind === 'document' ? lib.documents.find((d) => d.id === x.id)?.name : lib.conversations.find((d) => d.id === x.id)?.title)} · ${x.recipients.length}</span>${glyph('x', 13)}`,
          i,
          'attach',
          'Remove source',
        ),
      )
      .join('') +
    (chat && !sources.some((x) => x.kind === 'answer' || x.id === chat.id) && !live()
      ? btn(
          'include',
          'plus',
          'Include history',
          '',
          'include',
          'Share this conversation’s previous prompts and final answers with selected advisors',
        )
      : '')
  prompt.placeholder = chat
    ? 'Ask a follow-up or start a new turn…'
    : 'Ask a question, explore an idea, or attach a paper…'
  estimate()
}
function request() {
  return { prompt: prompt.value.trim() || '…', project, conversation: chat?.id || null, config: c, sources }
}
let previewId = 0
async function estimate() {
  const n = ++previewId
  try {
    const req = request()
    const plan = await api('preview', req)
    if (n !== previewId) return
    preview = plan
    const label =
      (c.mode === 'auto' && !c.classify ? lib.modes[plan.mode] + ' · ' : '') +
      (plan.mode === 'delegate' ? '≤ ' : '') +
      plan.count +
      ' call' +
      (plan.count === 1 ? '' : 's')
    $('#estimate').textContent = label
    $('#estimate').title = plan.stages.map((s) => stages[s.kind] + ' × ' + s.jobs.length).join(' → ')
    $('#estimate').className = plan.count > c.budget ? 'warn' : ''
  } catch (e) {
    if (n === previewId) {
      preview = null
      $('#estimate').textContent = 'Review settings'
      $('#estimate').title = e.message
    }
  }
}
function results() {
  if (!chat) {
    $('#results').innerHTML = ''
    return
  }
  const y = scroller.scrollTop,
    x = $('.tabs')?.scrollLeft || 0,
    col = $('.cards')?.scrollLeft || 0,
    g = $('.graph')?.scrollLeft || 0
  const history = chat.runs
    .slice(0, -1)
    .map(
      (r, i) =>
        `<details class="previous" data-prior="${i}"><summary>${h(r.prompt)}</summary><div></div></details>`,
    )
    .join('')
  const selected = opened ?? chat.runs.length - 1
  const r = chat.runs[selected]
  $('#results').innerHTML = history + display(r, lib, view, stack)
  scroller.scrollTop = y
  if ($('.tabs')) $('.tabs').scrollLeft = x
  if ($('.cards')) $('.cards').scrollLeft = col
  if ($('.graph')) $('.graph').scrollLeft = g
  if (view === null && $('.tabs .active')) {
    const tab = $('.tabs .active')
    if (tab.offsetLeft + tab.offsetWidth > $('.tabs').clientWidth)
      $('.tabs').scrollLeft = tab.offsetLeft - 30
  }
}
$('#results').addEventListener(
  'toggle',
  (e) => {
    const i = e.target.dataset.prior
    if (i === undefined || !e.target.open) return
    const r = chat.runs[i]
    e.target.lastElementChild.innerHTML =
      `<p>${h(lib.modes[r.mode])} · ${when(r.created)}</p>` +
      r.stages
        .map(
          (s) =>
            `<details><summary>${stages[s.kind]}</summary>${s.jobs.map((j) => `<h4>${h(teamLabel(getAgent(r.config, j.agent)))}</h4><div class="prose">${renderMarkdown(j.text || j.error)}</div>`).join('')}</details>`,
        )
        .join('') +
      btn('viewPrior', 'arrow-up-right', 'Open this turn', r.id, 'subtle')
  },
  true,
)
function tick() {
  clearInterval(liveTimer)
  if (live())
    liveTimer = setInterval(
      () =>
        document
          .querySelectorAll('[data-time]')
          .forEach((n) => (n.textContent = elapsed(Date.now() / 1000 - Number(n.dataset.time)))),
      1000,
    )
}
function followStream(r) {
  stream?.close()
  stream = watch(r.id, (next) => {
    if (run()?.id !== next.id) return
    chat.runs[chat.runs.length - 1] = next
    results()
    if (next.status !== 'running') {
      tick()
      compose()
      reload().catch(error)
    }
  })
  tick()
}
function setPrompt(value) {
  prompt.value = value
  resize()
  prompt.focus()
}
function resize() {
  prompt.style.height = 'auto'
  prompt.style.height = Math.min(210, prompt.scrollHeight) + 'px'
}
function newChat() {
  $('#toast').hidden = true
  if ($('#search')) {
    $('#search').value = ''
    searchMatches = null
    clearTimeout(searchTimer)
  }
  stream?.close()
  chat = null
  view = null
  opened = null
  sources = []
  c = defaults()
  actionOpts = {}
  if (narrow.matches) document.body.classList.remove('drawer')
  close()
  sidebar()
  results()
  compose()
  setPrompt('')
  tick()
}
async function openChat(id) {
  const data = await api('conversations/' + id)
  stream?.close()
  chat = data
  project = chat.project
  view = null
  sources = []
  actionOpts = {}
  c = resetConfig(run().config)
  if (narrow.matches) document.body.classList.remove('drawer')
  close()
  sidebar()
  compose()
  results()
  setPrompt('')
  scroller.scrollTop = 0
  tick()
  if (live()) followStream(run())
}
async function submit() {
  if (posting || live() || !prompt.value.trim()) return
  posting = true
  try {
    const req = request()
    const plan = await api('preview', req)
    if (plan.count > c.budget)
      throw Error('This run needs ' + plan.count + ' calls. Raise the call budget in Workflow settings.')
    if (
      (plan.count > 12 || c.writes || c.files?.length || c.tests) &&
      !confirm(
        `Start up to ${plan.count} provider calls?${c.files?.length ? '\nAll selected coding advisors will receive ' + c.files.join(', ') + '.' : ''}${c.writes ? '\nImplementers may write isolated copies.' : ''}${c.tests ? '\nThis will execute generated Python tests inside the local sandbox.' : ''}`,
      )
    )
      return
    const r = await api('run', req)
    if (!chat) chat = { id: r.conversation, title: r.prompt.slice(0, 72), runs: [], project }
    chat.runs.push(r)
    view = null
    actionOpts = {}
    sources = []
    prompt.value = ''
    compose()
    resize()
    results()
    scroller.scrollTop = 0
    followStream(r)
    await reload()
  } finally {
    posting = false
  }
}
function setMode(m) {
  const old = c.mode
  c.mode = m
  c.synthesis = m !== 'parallel'
  if (m !== 'coding') Object.assign(c, { writes: false, tests: false, tools: false, files: [] })
  if (m === 'brainstorm') c.criteria = { Originality: 5, Feasibility: 3, 'Scientific contribution': 4 }
  else if (old === 'brainstorm') c.criteria = initial().criteria
  if (m === 'delegate') c.propose = true
  close()
  compose()
  prompt.focus()
}
function saveAgent(id) {
  const manual = val('model') === 'manual'
  const model = manual ? val('manualID') : val('model')
  if (manual && !model) throw Error('Enter a model identifier.')
  const a = {
    id,
    provider: val('provider'),
    role: val('role'),
    effort: val('effort'),
    manual,
    model,
    participant: checked('participant'),
    implement: checked('implement'),
  }
  if (
    a.provider === 'agy' &&
    model &&
    !providers.find((p) => p.id === 'agy')?.models.some((m) => m.id === model)
  )
    throw Error('Choose an ID from the Google catalog.')
  const next = c.agents.filter((x) => x.id !== id)
  if (!a.participant && !next.some((x) => x.participant))
    throw Error('Keep at least one participating advisor.')
  const old = getAgent(c, id)
  if (old && (old.provider !== a.provider || old.model !== a.model)) {
    const size = sources.length
    sources = sources.filter((x) => !x.recipients.includes(id))
    if (sources.length !== size)
      setTimeout(() => toast('Advisor changed. Choose recipients again for affected sources.'), 100)
  }
  if (old) Object.assign(old, a)
  else c.agents.push(a)
  if (checked('chair')) c.chair = id
  close()
  compose()
}
function saveAdvanced() {
  const next = { ...c }
  for (const k of ['timeout', 'budget', 'rounds', 'concurrent']) {
    if (!get(k).checkValidity() || !val(k)) throw Error('Check the ' + k + ' limit.')
    next[k] = Number(val(k))
  }
  for (const k of ['chair', 'length', 'topology']) next[k] = val(k)
  for (const k of [
    'share',
    'consensus',
    'anonymous',
    'synthesis',
    'propose',
    'classify',
    'tools',
    'writes',
    'tests',
  ])
    next[k] = checked(k)
  next.files = val('files')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean)
  next.criteria = Object.fromEntries(
    val('criteria')
      .split('\n')
      .filter(Boolean)
      .map((line) => {
        const parts = line.match(/^(.+?)\s*=\s*(\d+)$/)
        if (!parts || +parts[2] < 1 || +parts[2] > 100)
          throw Error('Use one criterion per line, such as Clarity = 3.')
        return [parts[1].trim(), +parts[2]]
      }),
  )
  if (!Object.keys(next.criteria).length) throw Error('Provide at least one criterion.')
  c = next
  close()
  compose()
}
async function saveProject(id) {
  const old = lib.projects.find((p) => p.id === id) || {}
  const item = {
    ...old,
    name: val('name'),
    description: val('description'),
    workspace: val('workspace'),
    instructions: val('instructions'),
    notes: val('notes'),
    decisions: val('decisions'),
    defaults: checked('defaults') ? resetConfig(c) : checked('clearDefaults') ? null : old.defaults || null,
  }
  const saved = await api('projects', item)
  await reload()
  if (saved.id !== project) {
    project = saved.id
    newChat()
  } else {
    close()
    sidebar()
  }
}
function presets() {
  show(
    'Workflow presets',
    `<small>Presets save advisors, models and workflow settings in this project. They never enable file access or code execution on load.</small>
 ${Object.keys(proj().presets || {})
   .map(
     (name) =>
       `<div class="line">${btn('usePreset', 'book-copy', h(name), name)}<span class="grow"></span>${btn('deletePreset', 'trash-2', '', name, 'danger', 'Remove preset')}</div>`,
   )
   .join('')}
 ${field('Save current configuration', text('preset', '', 'Preset name'))}${footer('savePreset', 'Save preset')}`,
  )
}
function selectedSources() {
  return Array.from(dialog.querySelectorAll('[data-source]'))
    .filter((n) => n.querySelector('[name=include]').checked)
    .map((n) => ({
      id: n.dataset.source,
      kind: n.dataset.type,
      recipients: c.agents
        .filter((a) => n.querySelector('[name=share-' + a.id + ']').checked)
        .map((a) => a.id),
    }))
}
function sourcesPanel(draft = sources) {
  sourcePanel(lib, proj(), c, draft, chat?.id)
}
async function pasteText() {
  const body = val('pasted')
  if (!body) throw Error('Paste a conversation or document.')
  const title = val('pastedTitle') || 'Imported conversation'
  await importFiles([new File([body], title + '.md', { type: 'text/markdown' })])
}
async function importFiles(files) {
  const draft = selectedSources(),
    kind = val('kind')
  for (const file of files) {
    const form = new FormData()
    form.append('file', file)
    const res = await fetch('/api/documents?project=' + project + '&kind=' + encodeURIComponent(kind), {
      method: 'POST',
      headers: { 'X-Agora': '1' },
      body: form,
    })
    const doc = await res.json()
    if (!res.ok) throw Error(doc.error)
    draft.push({ kind: 'document', id: doc.id, recipients: [] })
  }
  await reload()
  sourcesPanel(draft)
  toast('Imported locally. Choose who receives each file.')
}
function runPanel(action = 'adjust', job) {
  const budget = (dialog.open && val('budget')) || run().config.budget,
    chair = (dialog.open && val('chair')) || run().config.chair
  const r = run(),
    next =
      action === 'round'
        ? r.config.agents.filter((a) => a.participant).length * 2 + Number(r.config.synthesis)
        : ['synthesize', 'critique'].includes(action)
          ? 1
          : action === 'retry'
            ? 1 + jobs(r).filter((j) => j.status === 'waiting').length
            : jobs(r).filter(
                (j) =>
                  j.status === 'waiting' ||
                  (action === 'resume' && ['canceled', 'failed', 'interrupted'].includes(j.status)),
              ).length
  actionOpts = { action, job }
  show(
    'Run controls',
    `<p>${r.calls} calls used. ${action === 'adjust' ? 'Choose what to run next.' : 'This action adds up to ' + next + ' calls.'}</p>
 ${field(action === 'critique' ? 'Reviewer and new chair' : 'Chair for future synthesis', select('chair', agentOptions(r.config), chair))}
 ${field('Maximum total calls', text('budget', budget, '', 'number', 'min="1" max="64"'))}
 ${action === 'adjust' ? `<footer>${r.status === 'completed' ? btn('round', 'messages-square', 'Debate round', '', 'subtle') + btn('synthesize', 'combine', 'Synthesize', '', 'primary') : btn('resume', 'play', 'Resume', '', 'primary')}</footer>` : footer('doAction', { synthesize: 'Synthesize', critique: 'Critique competing answers', retry: 'Retry', resume: 'Resume', continue: 'Continue without failures', round: 'Start round' }[action])}`,
  )
}
async function act(params) {
  const r = await api('runs/' + run().id + '/action', params)
  close()
  chat.runs[chat.runs.length - 1] = r
  if (r.status === 'running') {
    view = null
    followStream(r)
  }
  compose()
  results()
  await reload()
}
function exportPanel(r) {
  const a = (kind, id, fmt, label) =>
    `<a class="rowButton" download href="/api/export/${kind}/${id}?fmt=${fmt}">${glyph('download')}${label}</a>`
  show(
    'Export',
    a('run', r.id, 'json', 'Complete experimental run · JSON') +
      a('conversation', chat.id, 'json', 'Conversation · JSON') +
      a('conversation', chat.id, 'md', 'Conversation · Markdown') +
      btn('print', 'printer', 'Print current view or save as PDF', '', 'rowButton') +
      '<small>JSON includes exact requests and source text. Keep exports private.</small>',
  )
}
async function compare(r) {
  const matches = lib.conversations.filter((x) => x.project === project)
  show(
    'Compare workflows',
    `<p>${h(r.prompt)}</p>${field('Run the same prompt again', select('compareMode', lib.modes, r.mode))}${btn('reuse', 'arrow-right', 'Prepare new conversation', r.id, 'primary')}
 <p>${h('Or compare with a saved conversation. This does not send any requests.')}</p>${select('other', Object.fromEntries(matches.map((x) => [x.id, lib.modes[x.mode] + ' · ' + when(x.updated) + ' · ' + x.title])), matches.find((x) => x.id !== chat.id)?.id)}${footer('compareSaved', 'Compare saved turns')}`,
  )
}
function showComparison(other) {
  const displayOne = (r) =>
    `<article class="response"><b>${h(lib.modes[r.mode])} · ${r.calls} calls</b><p>${h(r.prompt)}</p>${r.stages
      .at(-1)
      .jobs.map((j) => `<div class="prose">${renderMarkdown(j.text || j.error)}</div>`)
      .join('')}</article>`
  show('Saved results', `<div class="row compare">${displayOne(run())}${displayOne(other)}</div>`, true)
}
const actions = {
  close,
  submit,
  settings: () => settingsPanel(lib.settings, providers),
  new: () => newChat(),
  sidebar: () => document.body.classList.toggle(narrow.matches ? 'drawer' : 'collapsed'),
  project: (id) => {
    project = id
    newChat()
  },
  editProject: (id) => projectPanel(lib.projects.find((x) => x.id === id)),
  createProject: () => projectPanel({}),
  saveProject,
  projectExport: (id) => location.assign('/api/export/project/' + id),
  open: openChat,
  viewPrior: (id) => {
    const i = chat.runs.findIndex((r) => r.id === id)
    show('Previous turn', `<pre>${h(JSON.stringify(chat.runs[i], null, 2))}</pre>`, true)
  },
  chatMenu: (id) =>
    show(
      'Conversation',
      field('Title', text('title', lib.conversations.find((x) => x.id === id).title)) +
        footer('rename', 'Save', btn('deleteChat', 'trash-2', 'Delete', id, 'danger'), id),
    ),
  rename: async (id) => {
    await api('conversations/' + id + '/rename', { title: val('title') })
    if (chat?.id === id) chat.title = val('title')
    await reload()
    close()
  },
  modes: () => modePanel(lib, c),
  setMode,
  advanced: () => advancedPanel(c, proj()),
  applySettings: saveAdvanced,
  chair: () =>
    show(
      'Choose a chair',
      field('Lead synthesis and coordination', select('chair', agentOptions(c), c.chair)) +
        footer('setChair', 'Apply'),
    ),
  setChair: () => {
    c.chair = val('chair')
    close()
    compose()
  },
  agent: (id) => agentPanel(c, providers, id),
  addAgent: () => {
    if (c.agents.length >= 8) throw Error('Eight advisors maximum.')
    agentPanel(c, providers, 'a' + crypto.randomUUID().slice(0, 7))
  },
  saveAgent,
  removeAgent: (id) => {
    const next = c.agents.filter((x) => x.id !== id)
    if (!next.some((a) => a.participant)) throw Error('Keep at least one participating advisor.')
    c.agents = next
    if (c.chair === id) c.chair = c.agents[0].id
    sources = sources
      .map((x) => ({ ...x, recipients: x.recipients.filter((k) => k !== id) }))
      .filter((x) => x.recipients.length)
    close()
    compose()
  },
  presets: () => {
    saveAdvanced()
    presets()
  },
  usePreset: (id) => {
    c = resetConfig(proj().presets[id])
    sources = []
    close()
    compose()
  },
  savePreset: async () => {
    const name = val('preset')
    if (!name) throw Error('Enter a name.')
    if (Object.hasOwn(proj().presets || {}, name) && !confirm('Replace this preset?')) return
    await api('projects', { ...proj(), presets: { ...proj().presets, [name]: resetConfig(c) } })
    await reload()
    close()
    toast('Preset saved.')
  },
  deletePreset: async (id) => {
    const p = structuredClone(proj())
    delete p.presets[id]
    await api('projects', p)
    await reload()
    presets()
  },
  sources: () => sourcesPanel(),
  pasteText,
  upload: () => $('#upload').click(),
  readSource: async (id) => {
    const doc = await api('documents/' + id)
    show(doc.name, `<pre>${h(doc.body)}</pre>` + footer('sources', 'Back to library'))
  },
  useSources: () => {
    const selected = selectedSources()
    if (selected.some((x) => !x.recipients.length))
      throw Error('Choose at least one recipient per selected source.')
    sources = sources.filter((x) => x.kind === 'answer').concat(selected)
    close()
    compose()
  },
  detach: (id) => {
    sources.splice(Number(id), 1)
    compose()
  },
  include: () =>
    sourcesPanel([
      ...sources,
      { id: chat.id, kind: 'conversation', recipients: c.agents.map((a) => a.id) },
    ]),
  savePrefs: async () => {
    lib.settings = await api('settings', {
      theme: val('theme'),
      instructions: val('instructions'),
      defaults: checked('defaults')
        ? resetConfig(c)
        : checked('clearDefaults')
          ? null
          : lib.settings.defaults || null,
    })
    theme(lib.settings.theme)
    close()
    top()
  },
  theme: async () => {
    const choice = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'
    theme(choice)
    top()
    lib.settings = await api('settings', { ...lib.settings, theme: choice })
  },
  refresh: async () => {
    toast('Checking CLIs and account catalogs…')
    providers = await api('check', {})
    compose()
    top()
    if (dialog.open) settingsPanel(lib.settings, providers)
    toast('Connection checks finished.')
  },
  test: async (id) => {
    if (!confirm('Send one short live test to ' + names[id] + ' using its subscription default?')) return
    newChat()
    c = initial()
    c.agents = [{ ...c.agents[0], provider: id, effort: 'low' }]
    c.length = 'brief'
    setPrompt('Reply with only the word hello.')
    compose()
    await submit()
  },
  stop: () => api('runs/' + run().id + '/stop', {}),
  cancel: (id) => api('runs/' + run().id + '/stop?job=' + id, {}),
  stage: (id) => {
    view = Number(id)
    results()
  },
  layout: () => {
    stack = !stack
    results()
  },
  views: () =>
    show(
      'Explore this run',
      Object.entries({
        flow: ['workflow', 'Workflow graph'],
        timeline: ['history', 'Timeline'],
        disagreements: ['scale', 'Disagreements'],
        sources: ['file-text', 'Sources'],
        logs: ['scroll-text', 'Execution logs'],
      })
        .map(([id, [icon, name]]) => btn('special', icon, name, id, 'rowButton'))
        .join(''),
    ),
  special: (id) => {
    view = id
    close()
    results()
  },
  inspect: (id) => {
    const j = jobs(run()).find((j) => j.id === id)
    show(
      'Call details',
      `<div class="line">${h(teamLabel(getAgent(run().config, j.agent)))} ${status(j.status)}</div>
  <h3>Exact request</h3><pre>${h(j.request || 'Waiting for inputs')}</pre>
  <h3>Recorded metadata</h3><pre>${h(JSON.stringify({ ...j, request: undefined, text: undefined }, null, 2))}</pre>`,
      true,
    )
  },
  exclude: (job) => act({ action: 'exclude', job }),
  doAction: () => act({ ...actionOpts, agent: val('chair'), budget: Number(val('budget')) }),
  copy: async (id) => {
    await navigator.clipboard.writeText(jobs(run()).find((j) => j.id === id).text)
    toast('Copied response.')
  },
  copycode: async (id, node) => {
    await navigator.clipboard.writeText(node.parentNode.querySelector('code').textContent)
    toast('Copied code.')
  },
  follow: (id) => {
    const j = jobs(run()).find((j) => j.id === id),
      a = getAgent(run().config, j.agent)
    c = { ...initial(), agents: [{ ...a, implement: false, participant: true }], chair: a.id }
    sources = [{ kind: 'answer', id, run: run().id, recipients: [a.id] }]
    compose()
    prompt.focus()
    toast('This turn includes the selected answer and its original prompt.')
  },
  recommend: (id) => {
    const r = run()
    setMode(jobs(r).find((j) => j.id === id).recommendation)
    setPrompt(r.prompt)
  },
  export: () => exportPanel(run()),
  print: () => {
    close()
    window.print()
  },
  compare: () => compare(run()),
  compareSaved: async () => showComparison((await api('conversations/' + val('other'))).runs.at(-1)),
  reuse: () => {
    const r = run(),
      mode = val('compareMode')
    newChat()
    c = resetConfig(r.config)
    setMode(mode)
    setPrompt(r.prompt)
    toast('Review source sharing before sending again.')
  },
  quit: async () => {
    if (confirm('Stop all active runs and shut down Agora?')) {
      await api('quit', {})
      stream?.close()
      close()
      document.body.innerHTML =
        '<main class="stopped"><h1>Agora is closed.</h1><p>Reopen Agora.app to continue.</p></main>'
    }
  },
}
for (const action of ['retry', 'resume', 'continue', 'synthesize', 'round', 'adjust', 'critique'])
  actions[action] = (id) => runPanel(action, id || undefined)
for (const [act, kind] of Object.entries({
  deleteProject: 'projects',
  deleteDoc: 'documents',
  deleteChat: 'conversations',
}))
  actions[act] = async (id) => {
    if (
      !confirm(
        kind === 'documents'
          ? 'Remove this document from the library? Previous runs retain their snapshots.'
          : 'Permanently delete this item, its history and all isolated code copies?',
      )
    )
      return
    await api('delete/' + kind + '/' + id, {})
    sources = sources.filter((x) => x.id !== id)
    await reload()
    if (kind === 'documents') sourcesPanel()
    else if (kind === 'projects' || chat?.id === id) newChat()
    else close()
  }
document.addEventListener('click', async (e) => {
  const node = e.target.closest('[data-action]')
  if (!node) return
  try {
    await actions[node.dataset.action]?.(node.dataset.id, node)
  } catch (err) {
    error(err)
  }
})
dialog.addEventListener('change', (e) => {
  if (e.target.name === 'provider')
    agentPanel(c, providers, $('[data-action="saveAgent"]').dataset.id, val('provider'))
  if (e.target.name === 'model') {
    $('#manual').hidden = val('model') !== 'manual'
    changeEfforts(
      providers.find((p) => p.id === val('provider')),
      val('model'),
      val('effort'),
    )
  }
  if (e.target.name === 'include')
    e.target.closest('.source').querySelector('.recipients').hidden = !e.target.checked
})
dialog.addEventListener('click', (e) => {
  if (e.target === dialog) close()
})
$('#upload').onchange = async (e) => {
  try {
    await importFiles(Array.from(e.target.files))
  } catch (err) {
    error(err)
  } finally {
    e.target.value = ''
  }
}
prompt.oninput = () => {
  resize()
  if (c.mode === 'auto') {
    clearTimeout(planTimer)
    planTimer = setTimeout(estimate, 150)
  }
}
prompt.onkeydown = (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    submit().catch(error)
  }
}
document.onkeydown = (e) => {
  if (!lib || dialog.open) return
  if ((e.metaKey || e.ctrlKey) && ['k', ',', 'o', 'b'].includes(e.key.toLowerCase())) {
    const k = e.key.toLowerCase()
    if (k === 'o' && !e.shiftKey) return
    e.preventDefault()
    if (k === 'k') {
      document.body.classList.remove('collapsed')
      document.body.classList.add('drawer')
      $('#search').focus()
    }
    if (k === ',') actions.settings()
    if (k === 'o') newChat()
    if (k === 'b') actions.sidebar()
  }
  if (e.key === 'Escape') document.body.classList.remove('drawer')
  if (e.key === 'Enter' && e.target.matches('.node')) actions.inspect(e.target.dataset.id)
}
async function boot() {
  await unlock()
  await reload()
  theme(lib.settings.theme)
  newChat()
  providers = await api('providers')
  top()
  compose()
  if (dialog.open && get('theme')) settingsPanel(lib.settings, providers)
}
boot().catch((e) => {
  if (!lib) {
    document.body.innerHTML =
      '<main class="stopped"><h1>Private workspace</h1><p>Open Agora.app from Finder to reconnect.</p></main>'
  } else error(e)
})
