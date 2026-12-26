import {canvas, edgeKey, otherEnd, graph} from 'graph'
import {byId, site, origin, base, missing, home, read, path, el, icon, button, note, section, row, without, paged, documents} from 'reader'

for (const control of document.querySelectorAll('[data-icon]')) control.prepend(icon(control.dataset.icon))

const inspector = byId('inspector')
const finder = byId('finder')
const filter = byId('filter')
const phrase = byId('phrase')
const sheet = byId('sheet')
const empty = byId('empty')
const trail = byId('trail')
const mobile = matchMedia('(max-width: 899px)')
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const nodes = new Map()
const types = new Map()
const predicates = new Map()
const declarations = []
const layers = new Map()
const edges = new Map()
const members = new Map()
const entries = new Map()
const run = `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`
const docs = documents(enter)
const directions = ['out', 'in']
const typeName = id => types.get(id)?.['rdfs:label'] || id
const name = id => nodes.get(id)?.['rdfs:label'] || id
const node = id => nodes.get(id) || {id, 'rdfs:label': id, 'rdf:type': '未找到'}
const href = id => nodes.get(id)?.href
const edgeLabel = e => e.predicate === null ? '继承' : predicates.get(e.predicate)?.['rdfs:label'] || e.predicate
const describe = edge => `${name(edge.subject)} → ${edgeLabel(edge)} → ${name(edge.object)}`
const typeEdges = id => declarations.filter(e => e.subject === id || e.object === id)
const edgesOf = id => view.mode === 'types' ? typeEdges(id) : edges.get(id) || []
/** The state of one history entry; `at` is the address it opens at, that of its center or `''` for the home page, and `rev` pins the center alone. */
const state = props => ({mode: 'instances', center: null, open: [], key: null, rev: null, predicate: null, note: null, trail: [], index: 0, camera: null, scroll: 0, full: false, opened: [], run, ...props})
let view = state({})
let request = new AbortController()
let noticeTimer
let order = []

function tell(message) {
  const notice = byId('notice')
  notice.textContent = message
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.textContent = '' }, 3200)
}

function tone(type) {
  const at = order.indexOf(type)
  if (view.mode === 'types') return {name: typeName(type), hue: 238, light: 48}
  return at < 0 ? {name: typeName(type), hue: 215, light: 50} : {name: typeName(type), hue: at * 137.508 % 360, light: [40, 58, 48][at % 3]}
}

function star(id) {
  const n = nodes.get(id), ontology = view.mode === 'types'
  return n ? {name: n['rdfs:label'], type: ontology ? 'type' : n['rdf:type'], meta: ontology ? id : typeName(n['rdf:type'])} : {name: id, type: '', meta: '未找到'}
}

const map = canvas({
  star, tone, describe, edgesOf,
  select: key => choose(key),
  toggle,
  up: id => go(view.trail.find(step => step.id === id)),
  recenter,
  moved: save,
})

function setSheet(full) {
  document.body.classList.toggle('reading', full)
  sheet.setAttribute('aria-expanded', full)
  sheet.setAttribute('aria-label', full ? '收起详情' : '展开详情')
  sheet.replaceChildren(icon(full ? 'down' : 'up'))
}
sheet.onclick = () => setSheet(sheet.getAttribute('aria-expanded') !== 'true')
setSheet(false)

/** One history entry per star, expansion and collapse; the address names the selected star or the center, and `history.state` the rest of the view. */
function snapshot() {
  Object.assign(view, {scroll: inspector.scrollTop, full: sheet.getAttribute('aria-expanded') === 'true', opened: Array.from(inspector.querySelectorAll('details'), d => d.open)})
}
function remember() {
  snapshot()
  if (history.state) history.replaceState(view, '', url(view))
}
let timer
function save() { clearTimeout(timer); timer = setTimeout(remember, 200) }
inspector.onscroll = save
/** The node a view's address names: the selected star when it is another node, else the center. */
const subject = next => next.key !== next.center && href(next.key) ? next.key : next.center
/** The address of a view: that node's own, else the address of its center with the revision that pins it. */
const url = next => `${base}${subject(next) !== next.center ? href(subject(next)) : `${next.at}${next.rev ? `?rev=${next.rev}` : ''}`}`
function go(step) {
  if (!step) return
  snapshot()
  history.go(step.index - view.index)
}
window.onpopstate = e => {
  snapshot()
  const next = e.state?.run === run ? entries.get(e.state.index) : e.state
  Array.isArray(next?.open) ? show(next, {restore: true}) : location.reload()
}

async function show(next, {restore = false, reveal = false, focusAction} = {}) {
  request.abort()
  request = new AbortController()
  const {signal} = request
  view = next
  entries.set(next.index, next)
  inspector.replaceChildren()
  byId('back').disabled = next.index < 1
  for (const mode of ['instances', 'types']) byId(mode).setAttribute('aria-pressed', mode === next.mode)
  document.body.dataset.mode = next.mode
  trail.replaceChildren(...next.trail.map(step => button('crumb', () => go(step), icon('up'), step.name)), el('span', 'crumb', name(next.center ?? next.predicate)))
  trail.hidden = !next.trail.length
  empty.hidden = !next.center && !next.note
  empty.textContent = next.note ?? (next.center ? '载入图谱…' : '选择一个节点开始')
  setSheet(restore ? next.full : mobile.matches && !!next.key)
  if (next.center) {
    try { await Promise.all(next.open.map(id => layer(id))) }
    catch (error) {
      if (!signal.aborted) { empty.hidden = false; empty.textContent = error.message }
      return
    }
    if (signal.aborted) return
  }
  const named = subject(next) ?? next.predicate
  document.title = named && !atLanding(next) ? `${name(named)} · ${site.name}` : site.name
  map.draw(next, reveal && !restore)
  empty.hidden = !!next.center
  render(signal, {restore, reveal, focusAction})
}

/** Push a view at the address it names. */
function move(build, options) {
  remember()
  const next = build(view)
  next.index = view.index + 1
  history.pushState(next, '', url(next))
  return show(next, options)
}

function update(patch, options = {}) {
  request.abort()
  request = new AbortController()
  Object.assign(view, patch)
  remember()
  map.light()
  render(request.signal, options)
}

function choose(key, reveal = false) {
  if (view.key === key) {
    if (reveal) map.locate(key, false)
    if (mobile.matches) setSheet(true)
    return
  }
  update({key}, {reveal})
  if (mobile.matches) setSheet(true)
}

function pageOf(id, rev) {
  if (!rev) {
    if (types.has(id)) return {mode: 'types', center: id, open: [id], key: id}
    if (predicates.has(id)) {
      const edge = declarations.find(e => e.predicate === id)
      return edge ? {mode: 'types', center: edge.subject, open: [edge.subject], key: edgeKey(edge), predicate: id} : {mode: 'types', predicate: id}
    }
  }
  return {center: id, open: [id], key: id, rev}
}

/** Make a star the center, behind the current one in the trail of upper levels. */
function arrive(page, at) {
  const trail = view.center ? [...view.trail, {id: view.center, name: name(view.center), index: view.index, mode: view.mode}] : []
  return move(() => state({...page, trail, at}), {reveal: true})
}

function enter(id, rev = null, at = href(id)) {
  const page = pageOf(id, rev)
  if (!rev && view.mode === page.mode && map.graph?.ids.has(id)) return choose(id, true)
  return arrive(page, at)
}
function recenter(id) { return arrive(pageOf(id), href(id)) }

/** The home page: the star of the home node with nothing selected, so the reader starts with the introduction and the catalogue. */
const landingView = () => ({at: '', mode: 'instances', center: home?.id ?? null, open: home ? [home.id] : []})
const atLanding = next => next.at === '' && next.mode === 'instances' && !next.trail.length && !next.key && !next.predicate && (home ? next.center === home.id : !next.center)
function goHome() {
  return atLanding(view) ? map.fit() : move(() => state(landingView()))
}

async function toggle(id, trigger, focusAction = false) {
  if (trigger?.hasAttribute('aria-busy')) return
  if (view.open.includes(id)) return fold(id)
  const current = view
  trigger?.setAttribute('aria-busy', 'true')
  try { await layer(id) } catch (error) { tell(error.message); return } finally { trigger?.removeAttribute('aria-busy') }
  if (view === current) move(view => ({...view, open: [...view.open, id]}), {focusAction})
}

function fold(id) {
  return move(view => {
    const next = {...view, open: view.open.filter(x => x !== id)}
    if (next.key && !graph(next, edgesOf).ids.has(next.key)) next.key = id
    return next
  })
}

function pickEdge(id, edge) {
  const key = edgeKey(edge)
  if (map.graph?.edges.has(key)) return choose(key, true)
  return move(view => ({...view, open: [...view.open, id], key})).then(() => map.locate(key, false))
}

byId('back').onclick = () => history.back()
byId('forward').onclick = () => history.forward()
document.querySelector('.brand').onclick = e => { e.preventDefault(); goHome() }
byId('types').onclick = () => {
  if (view.mode === 'types') return
  const current = nodes.get(view.key)?.['rdf:type']
  const target = types.has(current) ? current : [...types.keys()].sort((a, b) => typeEdges(b).length - typeEdges(a).length)[0]
  if (target) enter(target)
}
byId('instances').onclick = () => {
  if (view.mode === 'instances') return
  const back = view.trail.findLast(step => step.mode === 'instances')
  back ? go(back) : goHome()
}

function layer(id) {
  if (view.mode === 'types') return Promise.resolve([{items: typeEdges(id)}])
  let pending = layers.get(id)
  if (!pending) {
    pending = Promise.all(directions.map(async direction => {
      const group = {id, direction, items: []}
      for (let page, offset = 0; !page || page.next_offset != null; offset = page.next_offset) {
        page = await read(`${path(id)}/neighbors`, {direction, offset, limit: 1000})
        group.items.push(...page.items)
        for (const n of [page.node, ...Object.values(page.nodes)]) nodes.set(n.id, n)
      }
      return group
    }))
    pending.then(groups => edges.set(id, groups.flatMap(group => group.items)), () => layers.delete(id))
    layers.set(id, pending)
  }
  return pending
}

function title(kind, text, id, symbol) {
  const head = el('div', 'title', el('div', 'kind', icon(symbol), kind), el('h1', '', text), el('small', '', id === text ? '' : id))
  if (!reduced.matches) head.animate([{opacity: .35, transform: 'translateY(5px)'}, {opacity: 1, transform: 'none'}], {duration: 170, easing: 'ease-out'})
  return head
}
const typeLink = id => !types.has(id) ? el('span', '', id) : button('inline type', () => enter(id), icon('layers'), typeName(id))
function endpoints(e, definition) {
  const end = id => button('list-row', () => definition ? enter(id) : choose(id, true),
    icon(definition ? 'layers' : 'cube'), row(name(id), `${definition ? '类型' : typeName(node(id)['rdf:type'])} · ${id}`), icon('right'))
  return el('div', 'endpoints', end(e.subject), el('div', 'direction', icon('down'), edgeLabel(e)), end(e.object))
}
function constraints(panel, id) {
  const p = predicates.get(id)
  if (!p) { panel.append(note('没有关系定义')); return }
  const {'rdfs:domain': domain, 'rdfs:range': range, ...fields} = p.properties
  const data = section('属性声明')
  for (const [key, type] of [['定义域', domain], ['值域', range]]) {
    data.append(el('div', 'constraint', el('span', '', key), ...(type ? [type].flat().map(typeLink) : ['未声明'])))
  }
  panel.append(data)
  if (p['rdfs:comment']) data.append(note(p['rdfs:comment']))
  data.append(docs.fields(without(fields, 'kind', 'value_type'), {}))
}
function edgePanel(panel, edge) {
  const definition = view.mode === 'types'
  const kind = edge.predicate === null ? '类型继承' : definition ? '关系定义' : '实例关系'
  panel.append(title(kind, edgeLabel(edge), edge.predicate || 'rdfs:subClassOf', 'link'), endpoints(edge, definition))
  if (edge.predicate !== null) constraints(panel, edge.predicate)
  return !definition && docs.evidence(panel, edge)
}
function typePanel(panel, n, signal) {
  if (n['rdfs:comment']) panel.append(note(n['rdfs:comment']))
  if (n.properties['rdfs:subClassOf']?.length) panel.append(section('上位类型', ...n.properties['rdfs:subClassOf'].map(typeLink)))
  const parents = new Set([n.id])
  const fields = section('字段定义')
  for (const id of parents) {
    const ancestor = types.get(id)
    if (!ancestor) continue
    const p = ancestor.properties
    for (const parent of p['rdfs:subClassOf'] || []) parents.add(parent)
    for (const [key, spec] of Object.entries(p.fields || {})) {
      const required = spec.required || p.required?.includes(key)
      fields.append(el('div', 'field', row(key, (spec.type || spec) + (required ? ' · 必填' : '')), id === n.id ? '' : typeLink(id)))
    }
  }
  if (fields.childElementCount) panel.append(fields)
  const box = section('直接实例')
  const summary = el('small')
  box.firstChild.append(summary)
  panel.append(box)
  const loaded = paged(box, async page => {
    const kept = members.get(n.id)
    if (!page.offset && kept) return kept
    const result = await read('nodes', {...page, rdf_type: n.id}, signal)
    if (kept) { kept.items.push(...result.items); kept.next_offset = result.next_offset }
    else members.set(n.id, result)
    return result
  }, hitRow, {summary, empty: '暂无直接实例'})
  const definitions = section('类型目录')
  for (const t of types.values()) definitions.append(typeLink(t.id))
  panel.append(definitions)
  if (predicates.size) {
    const list = section('关系定义')
    for (const p of predicates.values()) list.append(button('inline type', () => enter(p.id), icon('link'), p['rdfs:label']))
    panel.append(list)
  }
  return loaded
}

/** Every direct relation of the selected star, both ways, with the actions on its neighbors. */
function related(panel, id, groups, actions) {
  const block = section('直接关系')
  const list = el('div')
  block.append(list)
  panel.append(block)
  const all = [...new Map(groups.flatMap(group => group.items).map(edge => [edgeKey(edge), edge])).values()]
  if (view.trail.some(step => step.id === id)) actions.append(button('primary', () => go(view.trail.find(step => step.id === id)), icon('up'), '返回上一层'))
  else if (id !== view.center && map.graph?.ids.has(id) && all.length) {
    const on = view.open.includes(id)
    actions.append(button(on ? 'secondary' : 'primary', event => toggle(id, event.currentTarget, event.detail === 0), icon(on ? 'minus' : 'open'), on ? '收起邻居' : '展开全部邻居'))
  }
  if (map.graph?.ids.has(id)) actions.append(button('secondary', () => map.locate(id), icon('target'), '定位'))
  for (const direction of directions) {
    const items = all.filter(edge => (edge.subject === id ? 'out' : 'in') === direction)
    if (!items.length) continue
    const outgoing = direction === 'out'
    const sub = el('div', 'group')
    sub.append(el('h3', '', outgoing ? '指向' : '来自', el('small', '', `${items.length}`)))
    for (const e of items) {
      const b = button('list-row', () => pickEdge(id, e), icon(outgoing ? 'arrow' : 'incoming'), row(name(otherEnd(e, id)), edgeLabel(e)), icon('right'))
      b.title = describe(e)
      sub.append(b)
    }
    list.append(sub)
  }
  if (!list.childElementCount) list.append(note('没有直接关系'))
}

async function render(signal, {restore, reveal, focusAction} = {}) {
  const panel = el('div', 'reader')
  inspector.replaceChildren(panel)
  inspector.scrollTop = 0
  const {key, predicate, mode} = view
  const rev = key === view.center ? view.rev : null
  docs.select(rev ? null : key)
  if (predicate) {
    panel.append(title('关系定义', predicates.get(predicate)['rdfs:label'], predicate, 'link'))
    constraints(panel, predicate)
  } else if (!key) {
    panel.append(title(mode === 'types' ? '类型' : '实例', site.name, '', 'network'))
    panel.append(note('单击节点查看详情，双击节点以它为中心。节点旁的 ＋ 展开它的全部直接关系，− 原地收起；拖动平移，滚轮或双指缩放。'), button('primary', search, icon('search'), '查找节点'))
    if (site.root_type && mode === 'instances') panel.append(note(`实例图只显示 ${typeName(site.root_type)} 及其子类。`))
    if (types.size) {
      const catalog = el('details', 'catalog', el('summary', '', `类型 · ${types.size}`, icon('down')))
      catalog.append(el('div', 'chips', ...[...types.values()].map(n => button('inline type', () => enter(n.id), icon('layers'), n['rdfs:label']))))
      panel.append(catalog)
    }
    if (predicates.size) {
      const catalog = el('details', 'catalog', el('summary', '', `关系定义 · ${predicates.size}`, icon('down')))
      catalog.append(el('div', 'chips', ...[...predicates.values()].map(p => button('inline type', () => enter(p.id), icon('link'), p['rdfs:label']))))
      panel.append(catalog)
    }
  } else if (map.graph?.edges.has(key)) {
    await edgePanel(panel, map.graph.edges.get(key))
  } else {
    const n = node(key)
    const definition = mode === 'types'
    const actions = el('div', 'actions')
    const info = el('div')
    const relations = el('div')
    const head = title(rev ? `固定修订 #${rev}` : definition ? '类型' : typeName(n['rdf:type']), n['rdfs:label'], n.id, definition ? 'layers' : 'cube')
    if (!definition && types.has(n['rdf:type'])) head.firstChild.replaceChildren(...(rev ? [`固定修订 #${rev} · `] : []), typeLink(n['rdf:type']))
    panel.append(head, ...(rev ? [note('修订固定的是字段与正文；星图与“直接关系”是当前关系，不含修订当时的关系。')] : []), actions, info, relations)
    let loaded
    if (definition) {
      related(relations, key, [{items: typeEdges(key)}], actions)
      loaded = typePanel(info, n, signal)
    } else {
      const [result, links] = await Promise.allSettled([read(path(key), {rev}, signal), layer(key)])
      if (signal.aborted) return
      if (result.status === 'fulfilled') {
        const data = result.value
        head.querySelector('h1').textContent = data.entity['rdfs:label']
        head.querySelector('small').textContent = data.entity['rdfs:label'] === key ? `#${data.entity.rev}` : data.entity.ref
        loaded = docs.content(info, data, rev, panel)
      } else info.append(note(result.reason.message))
      if (links.status === 'fulfilled') related(relations, key, links.value, actions)
      else relations.append(note(links.reason.message))
    }
    if (focusAction && document.activeElement === document.body) actions.firstElementChild?.focus()
    await loaded
  }
  if (restore && !signal.aborted) {
    inspector.querySelectorAll('details').forEach((d, i) => { d.open = !!view.opened[i] })
    inspector.scrollTop = view.scroll || 0
  }
  if (reveal && key != null && view.camera) map.locate(key, false)
}

function hitRow(n) {
  const b = button('list-row', () => {
    finder.close()
    nodes.set(n.id, n)
    enter(n.id, null, n.href)
  }, icon(n['rdf:type'] === 'owl:Class' ? 'layers' : n['rdf:type'] === 'owl:ObjectProperty' ? 'link' : 'cube'), row(n['rdfs:label'], `${typeName(n['rdf:type'])} · ${n.id}`), icon('right'))
  if (n.snippet && n.snippet !== n['rdfs:label'] && n.source_kind !== 'python') b.querySelector('.item').append(el('small', 'snippet', n.snippet))
  return b
}
let findRequest, searchTimer
function results() {
  clearTimeout(searchTimer)
  findRequest?.abort()
  findRequest = new AbortController()
  const {signal} = findRequest
  const query = {phrase: phrase.value.trim(), rdf_type: filter.value}
  const hits = byId('hits')
  const summary = byId('summary')
  hits.replaceChildren()
  summary.textContent = ''
  paged(hits, page => read('nodes', {...page, ...query}, signal), hitRow, {empty: '没有匹配项', summary})
}
function search() {
  finder.showModal()
  phrase.focus()
  phrase.select()
  results()
}
byId('find').onclick = search
byId('dismiss').onclick = () => finder.close()
finder.onclose = () => { findRequest?.abort(); clearTimeout(searchTimer) }
finder.onclick = e => { if (e.target === finder) finder.close() }
byId('query').onsubmit = e => { e.preventDefault(); results() }
phrase.oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(results, 160) }
filter.onchange = results
finder.onkeydown = e => {
  if (!['ArrowDown', 'ArrowUp'].includes(e.key) || e.target === filter) return
  e.preventDefault()
  const choices = [phrase, ...byId('hits').querySelectorAll('button')]
  const step = e.key === 'ArrowDown' ? 1 : -1
  choices[(choices.indexOf(e.target) + step + choices.length) % choices.length].focus()
}
document.onkeydown = e => {
  if (finder.open || e.ctrlKey || e.metaKey) return
  if (e.key === '/') { e.preventDefault(); search() }
  if (e.key === 'Escape') setSheet(false)
}

const themes = [null, 'light', 'dark']
const theme = byId('theme')
const current = () => document.documentElement.dataset.theme ?? null
function paint(value) {
  if (value) document.documentElement.dataset.theme = value
  else delete document.documentElement.dataset.theme
  theme.replaceChildren(icon(value === 'light' ? 'sun' : value === 'dark' ? 'moon' : 'theme'))
  theme.setAttribute('aria-label', `主题：${{light: '浅色', dark: '深色'}[value] || '跟随系统'}`)
}
theme.onclick = () => {
  const next = themes[(themes.indexOf(current()) + 1) % themes.length]
  paint(next)
  next ? localStorage.setItem('theme', next) : localStorage.removeItem('theme')
}
paint(current())

async function start() {
  for (const n of [origin, home]) if (n) nodes.set(n.id, n)
  try {
    const catalogue = await read('types')
    for (const n of catalogue.types) {
      nodes.set(n.id, n)
      types.set(n.id, n)
      filter.add(new Option(n['rdfs:label'], n.id))
    }
    for (const t of types.values()) for (const id of t.properties['rdfs:subClassOf'] || []) if (types.has(id)) declarations.push({subject: t.id, predicate: null, object: id})
    for (const p of catalogue.predicates) {
      nodes.set(p.id, p)
      predicates.set(p.id, p)
      const {'rdfs:domain': domain, 'rdfs:range': range} = p.properties
      for (const subject of [domain].flat()) for (const object of [range].flat()) {
        if (types.has(subject) && types.has(object)) declarations.push({subject, predicate: p.id, object})
      }
    }
    order = [...types.keys()].sort()
  } catch { tell('类型信息暂时不可用') }
  const query = new URLSearchParams(location.search), kept = history.state
  const rev = /^\d+$/.test(query.get('rev')) ? Number(query.get('rev')) : null
  const at = missing ? location.pathname.slice(base.length) + location.search : origin?.href ?? ''
  const page = origin ? pageOf(origin.id, rev) : missing ? {note: `此地址没有对应的节点：${missing}`} : landingView()
  const next = state({index: Number.isInteger(kept?.index) ? kept.index : 0, trail: Array.isArray(kept?.trail) && kept.at === at ? kept.trail : [], ...page, at})
  history.replaceState(next, '', url(next))
  show(next, {reveal: true})
}
start()
