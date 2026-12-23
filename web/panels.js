import { esc as h } from './core.js'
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
} from './ui.js'

const effortList = (p, model) =>
  Object.fromEntries(
    ['', ...(p?.models?.find((x) => x.id === model)?.efforts || p?.efforts || [])].map((e) => [
      e,
      e || 'Provider default',
    ]),
  )
export function modePanel(lib, c) {
  show(
    'Collaboration mode',
    `<div class="choices">${Object.entries(lib.modes)
      .map(([m, name]) =>
        btn(
          'setMode',
          modes[m][0],
          `<span>${h(name)}<small>${modes[m][1]}</small></span>${m === c.mode ? glyph('check') : ''}`,
          m,
          m === c.mode ? 'selected' : '',
        ),
      )
      .join('')}</div>`,
  )
}
export function agentPanel(c, providers, id, provider = null) {
  const a = getAgent(c, id) || { id, provider: 'codex', participant: true },
    fresh = !getAgent(c, id)
  provider = provider || a.provider
  const p = providers.find((p) => p.id === provider),
    same = provider === a.provider,
    model = same ? a.model : ''
  const list = Object.fromEntries([
    ['', 'Provider default' + (p?.default ? ' · ' + p.default : '')],
    ...(p?.models || []).map((m) => [m.id, m.name + '  ·  ' + m.id]),
    ['manual', 'Enter a model identifier…'],
  ])
  const manual = !!model && (a.manual || !Object.hasOwn(list, model))
  show(
    fresh ? 'Add an advisor' : 'Advisor settings',
    `<div class="row">${field('Provider', select('provider', names, provider))}${field('Reasoning effort', select('effort', effortList(p, model), same ? a.effort : ''))}</div>
 ${p ? status(p.auth) : '<small>Checking connection…</small>'}
 ${field('Model', select('model', list, manual ? 'manual' : model), p?.note)}
 <div id="manual" ${manual ? '' : 'hidden'}>${field('Exact model identifier', text('manualID', manual ? model : '', 'Enter an identifier or supported alias'))}</div>
 ${field('Role or assignment', area('role', a.role, 'Optional · e.g. methodology reviewer or architect'))}
 ${check('chair', 'Use as chair and coordinator', c.chair === id)}
 ${check('participant', 'Participate in independent stages', a.participant)}
 ${c.mode === 'coding' ? check('implement', 'Designate as implementer', a.implement) : ''}
 <small>Model requests use this provider’s account. Unlisted identifiers may fail. Agora never selects a replacement.</small>
 ${footer('saveAgent', 'Apply', !fresh && c.agents.length > 1 ? btn('removeAgent', 'trash-2', 'Remove', id, 'danger') : '', id)}`,
  )
}
export function changeEfforts(p, model, current) {
  const list = effortList(p, model)
  document.querySelector('[name=effort]').outerHTML = select('effort', list, current)
}
const num = (key, title, c, min, max) =>
  field(title, text(key, c[key], '', 'number', `min="${min}" max="${max}"`))
export function advancedPanel(c, proj) {
  const links = agentOptions(c)
  show(
    'Workflow settings',
    `
 <div class="subheading">Advisors ${btn('addAgent', 'plus', 'Add')}</div>
 ${c.agents.map((a, i) => btn('agent', null, badge(a.provider) + `<span>${h(teamLabel(a))}</span>${a.id === c.chair ? glyph('crown') : ''}${glyph('chevron-right')}`, a.id, 'rowButton')).join('')}
 ${field('Chair / coordinator', select('chair', links, c.chair))}
 <div class="row">${field('Response length', select('length', { brief: 'Brief', standard: 'Standard', detailed: 'Detailed' }, c.length))}${field('Communication', select('topology', { all: 'All to all', ring: 'Ring', chair: 'Through chair' }, c.topology))}</div>
 ${check('synthesis', 'Finish with a chair synthesis', c.synthesis)}
 ${check('anonymous', 'Use anonymous labels in reviews', c.anonymous)}
 ${check('share', 'Share earlier responses between peers', c.share)}
 <small>The first answers are independent. Synthesis receives eligible prior work even when peer sharing is off. Source restrictions always apply.</small>
 ${check('consensus', 'Seek consensus when supported by evidence', c.consensus)}
 ${c.mode === 'delegate' ? check('propose', 'Ask the chair to divide responsibilities', c.propose) : ''}
 ${c.mode === 'auto' ? check('classify', 'Ask the chair for a recommendation only (one call)', c.classify) : ''}
 <details open><summary>Limits & rounds</summary><div class="row">${num('concurrent', 'Concurrent calls', c, 1, 6)}${num('timeout', 'Timeout in seconds', c, 5, 3600)}</div>
 <div class="row">${num('budget', 'Call budget', c, 1, 64)}${num('rounds', 'Review rounds', c, 1, 4)}</div>
 <small>Rounds apply to Council, Debate and Theory building. Up to 64 provider calls per run including retries.</small></details>
 <details ${['brainstorm', 'council'].includes(c.mode) ? 'open' : ''}><summary>Evaluation criteria</summary>
 ${field(
   'One criterion and weight per line',
   area(
     'criteria',
     Object.entries(c.criteria)
       .map(([k, v]) => k + ' = ' + v)
       .join('\n'),
   ),
   'Use relative weights from 1 to 100. Example · Originality = 5',
 )}</details>
 ${
   c.mode === 'coding'
     ? `<details open><summary>Coding permissions</summary>
 <p>${h(proj.workspace || 'Select a folder in Project settings before using files.')}</p>
 ${field('Relative paths, one per line', area('files', (c.files || []).join('\n'), 'src/main.py'), 'Every coding advisor receives the text of these files. Avoid sensitive data.')}
 ${check('writes', 'Write isolated copies for designated implementers', c.writes)}
 ${check('tools', 'Check Python and JSON syntax locally', c.tools)}
 ${check('tests', 'Run test_*.py in the macOS sandbox', c.tests)}
 <small>Generated code is untrusted. Only enable tests for material you trust. No shell, external services or original-directory writes. A separate reviewer is required for writes. Merge manually after review.</small></details>`
     : ''
 }
 ${footer('applySettings', 'Apply settings', btn('presets', 'book-copy', 'Presets'))}`,
  )
}
export function projectPanel(p) {
  show(
    p.id ? 'Project settings' : 'New project',
    `
 ${field('Project name', text('name', p.name, 'Research project'))}
 ${field('Description', text('description', p.description))}
 ${field('Project instructions', area('instructions', p.instructions, 'Shared with advisors on each new turn'))}
 ${field('Working directory', text('workspace', p.workspace, '/absolute/path/to/project'), 'Only explicitly selected coding files are read.')}
 ${field('Private notes', area('notes', p.notes))}
 ${field('Decisions', area('decisions', p.decisions))}
 ${check('defaults', 'Use current advisors and workflow as project defaults', false)}
 ${p.defaults ? check('clearDefaults', 'Clear saved project defaults', false) : ''}
 <small>Notes and decisions stay local. Permissions are reset when loading defaults.</small>
 ${footer('saveProject', 'Save project', p.id ? btn('projectExport', 'download', 'Export', p.id) + (p.id !== 'inbox' ? btn('deleteProject', 'trash-2', '', p.id, 'danger', 'Delete project') : '') : '', p.id || '')}`,
  )
}
export function settingsPanel(prefs, providers) {
  show(
    'Settings',
    `
 ${field('Appearance', select('theme', { system: 'Use macOS appearance', light: 'Light', dark: 'Dark' }, prefs.theme || 'system'))}
 ${field('Global instructions', area('instructions', prefs.instructions, 'Shared with all advisors on new turns'))}
 ${check('defaults', 'Save current advisors and workflow as global defaults', false)}
 ${prefs.defaults ? check('clearDefaults', 'Clear saved global defaults', false) : ''}
 <div class="subheading">Connections ${btn('refresh', 'refresh-cw', 'Refresh models')}</div>
 <small>Uses your installed CLIs. Refresh checks access without sending a prompt. Test sends a brief live prompt using one call.</small>
 ${
   providers
     .map(
       (
         p,
       ) => `<div class="connection"><div class="line">${badge(p.id)}<b>${h(p.name)}</b><small>${h(p.version)}</small><span class="grow"></span>${status(p.installed ? p.auth : 'missing')}</div>
 <small>${p.models.length ? h(p.models.length) + ' models · ' : ''}${h(p.stream)}${p.default ? ' · ' + h(p.default) + ' ' + h(p.effort) : ''}</small>
 <small>${h(p.note)}</small>${btn('test', 'play', 'Test connection', p.id, 'subtle')}</div>`,
     )
     .join('') || '<p>Checking installed CLIs…</p>'
 }
 <details><summary>Local storage & permissions</summary><p>History, source text, request snapshots and code copies are stored in the .agora folder. Deleting source files from the library preserves earlier run snapshots. Delete those conversations to remove their copies.</p><p>Official CLIs may keep their own history and apply account-level settings. Managed rules and pre-existing Google integrations can still apply. Use trusted configurations. Do not share secrets.</p></details>
 ${footer('savePrefs', 'Save settings', btn('quit', 'power', 'Quit Agora', '', 'danger'))}`,
  )
}
export function sourcePanel(lib, proj, c, selections, conv) {
  const groups = [
    ['document', 'Documents', lib.documents],
    ['conversation', 'Previous conversations', lib.conversations],
  ]
  show(
    'Context & attachments',
    `
 <small>Select material and its recipients. Responses derived from a source inherit its restrictions within this run. Reattaching a conversation shares its visible prompts and last completed answers as a new source.</small>
 <div class="row">${field('Source type', select('kind', { 'Original source': 'Original source', 'Previous AI response': 'Previous AI response', 'My writing': 'My writing' }, 'Original source'))}
 ${btn('upload', 'file-plus-2', 'Import files', '', 'subtle')}</div>
 <small>PDF, Markdown, plain text, JSON, CSV or TeX · up to 10 MB per file</small>
 <details><summary>Paste a conversation or text</summary>${field('Title', text('pastedTitle', '', 'Imported conversation'))}${field('Text', area('pasted', '', 'Paste the material here…'))}${btn('pasteText', 'plus', 'Add to library', '', 'subtle')}</details>
 ${groups
   .map(
     ([kind, title, items]) =>
       `<div class="subheading">${title}</div>${
         items
           .filter((x) => x.project === proj.id)
           .map((x) => {
             const sel = selections.find((i) => i.kind === kind && i.id === x.id)
             return `<div class="source" data-source="${x.id}" data-type="${kind}"><div class="line">
    ${check('include', (x.name || x.title) + (x.id === conv ? ' (this chat)' : ''), !!sel)}
    ${kind === 'document' ? `<span class="grow"></span>${btn('readSource', 'eye', '', x.id, '', 'Inspect source')}${btn('deleteDoc', 'trash-2', '', x.id, 'danger', 'Delete document')}` : ''}</div>
    <div class="recipients" ${sel ? '' : 'hidden'}>${x.kind ? `<small>${h(x.kind)} · ${x.size.toLocaleString()} characters</small>` : ''}
    ${c.agents.map((a, i) => check('share-' + a.id, `${i + 1} · ${teamLabel(a)}`, !!sel?.recipients.includes(a.id))).join('')}</div></div>`
           })
           .join('') || '<small>No items in this project yet.</small>'
       }`,
   )
   .join('')}
 ${footer('useSources', 'Use selected context')}`,
  )
}
