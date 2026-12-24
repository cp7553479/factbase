import {canvas, edgeKey, otherEnd} from './graph.js'
import {byId, site, center, read, path, el, icon, button, note, section, row, without, paged, documents} from './reader.js'

for (const control of document.querySelectorAll('[data-icon]')) control.prepend(icon(control.dataset.icon))
const inspector = byId('inspector')
const finder = byId('finder')
const filter = byId('filter')
const phrase = byId('phrase')
const sheet = byId('sheet')
const mobile = matchMedia('(max-width: 899px)')
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const nodes = new Map()
const types = new Map()
const predicates = new Map()
const declarations = []
const docs = documents(openNode)
const directions = ['out', 'in']
const typeName = id => types.get(id)?.name || id
const edgeLabel = e => e.predicate === null ? '继承' : predicates.get(e.predicate)?.name || e.predicate
const describe = edge => `${name(edge.subject)} → ${edgeLabel(edge)} → ${name(edge.object)}`
const node = id => nodes.get(id) || {id, name: id, type: '未找到'}
const name = id => node(id).name
const viewOf = (root, mode = 'instances') => ({mode, root, key: root, edges: [], pages: new Map(), camera: null})
let view = viewOf(null)
let request = new AbortController()
let pending = new Map()
let noticeTimer
let offset = 0
const historyViews = []

function tell(message) {
  const notice = byId('notice')
  notice.textContent = message
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.textContent = '' }, 3200)
}

function nodeLabel(elm, id, ids) {
  const n = node(id)
  const definition = view.mode === 'types'
  const duplicate = ids.get(n.name) > 1
  const meta = definition ? n.id : typeName(n.type)
  const mark = definition ? 'layers' : ['source', 'evidence'].includes(n.type) ? 'book' : 'cube'
  elm.dataset.mark = mark
  elm.title = `${n.name} · ${n.id}`
  elm.setAttribute('aria-label', `${n.name}，${meta}${duplicate ? `，${id}` : ''}`)
  elm.replaceChildren(el('span', 'node-meta', icon(mark), duplicate && !definition ? `${meta} · ${id}` : meta), el('b', '', n.name))
}

const map = canvas({nodeLabel, edgeLabel, name, describe, select: key => choose(key), toggle})
function setSheet(full) {
  document.body.classList.toggle('reading', full)
  sheet.setAttribute('aria-expanded', full)
  sheet.setAttribute('aria-label', full ? '收起详情' : '展开详情')
  sheet.replaceChildren(icon(full ? 'down' : 'up'))
}
sheet.onclick = () => setSheet(sheet.getAttribute('aria-expanded') !== 'true')
setSheet(false)

function remember() {
  if (!historyViews.length) return
  historyViews[offset] = {...view,
    scroll: inspector.scrollTop, full: sheet.getAttribute('aria-expanded') === 'true',
    opened: Array.from(inspector.querySelectorAll('details'), d => d.open)}
}
function move(next, {replace = false, animate = false, reveal = false, restore = false, detail, focusAction} = {}) {
  if (!restore) {
    if (!replace) { remember(); offset = historyViews.length ? offset + 1 : 0 }
    historyViews.splice(offset, Infinity, next)
  }
  request.abort()
  pending = new Map()
  request = new AbortController()
  const redraw = next.edges !== view.edges || next.root !== view.root || !map.graph
  view = next
  byId('back').disabled = offset === 0
  byId('forward').disabled = offset === historyViews.length - 1
  for (const mode of ['instances', 'types']) byId(mode).setAttribute('aria-pressed', mode === view.mode)
  byId('empty').hidden = !!view.root
  if (!view.root) byId('empty').textContent = view.mode === 'types' ? '没有可展示的类型' : '暂无相连的节点'
  document.body.dataset.mode = view.mode
  if (redraw) map.draw(view, animate)
  else map.highlight(view, reveal)
  const url = new URL(location.href)
  const id = view.document?.id || (map.graph.ids.has(view.key) ? view.key : view.root)
  if (id) url.searchParams.set('node', id)
  else url.searchParams.delete('node')
  if (view.document?.rev) url.searchParams.set('rev', view.document.rev)
  else url.searchParams.delete('rev')
  history.replaceState(null, '', url)
  setSheet(restore ? !!next.full : !!view.document && mobile.matches)
  render(request.signal, {restore, detail, focusAction})
}
function travel(delta) {
  if (!historyViews[offset + delta]) return
  remember()
  offset += delta
  const entry = historyViews[offset]
  move({...entry}, {restore: true})
}
byId('back').onclick = () => travel(-1)
byId('forward').onclick = () => travel(1)

function choose(key, reveal = false) {
  if (view.key === key && !view.document) {
    if (reveal) map.locate(key)
    if (mobile.matches) setSheet(true)
    return
  }
  move({...view, key, document: null}, {reveal})
}
function up() {
  move({...view.parent}, {animate: true})
}
byId('up').onclick = up

function layer(id, edges, expanded, key = id, focusAction = false) {
  const parent = id === view.root ? view.parent : view
  const next = {...viewOf(id, view.mode), parent, pages: view.pages, edges, expanded, key}
  move(next, {animate: true, focusAction})
  if (key !== id) map.locate(key, false)
}
function pickEdge(id, edge) {
  const key = edgeKey(edge)
  if (map.graph.edges.has(key)) choose(key, true)
  else layer(id, [...(id === view.root ? view.edges : entryEdges(id)), edge], false, key)
}
function entryEdges(id) {
  const other = id === view.root ? view.parent?.root : id
  return view.edges.filter(e => otherEnd(e, view.root) === other)
}
function loading(key, fetchPage) {
  const requests = pending
  if (!requests.has(key)) requests.set(key, fetchPage().finally(() => requests.delete(key)))
  return requests.get(key)
}
function firstPages(id, signal) {
  if (view.mode === 'types') return [{items: typeEdges(id)}]
  const pages = view.pages
  return pages.get(id) || loading(id, async () => {
    const groups = await Promise.all(directions.map(d => neighbors(id, d, 0, signal)))
    pages.set(id, groups)
    return groups
  })
}
function loadPage(group, signal) {
  return loading(group, async () => {
    const page = await neighbors(group.id, group.direction, group.next_offset, signal)
    group.items.push(...page.items)
    group.next_offset = page.next_offset
  })
}
async function toggle(id, trigger, focusAction = false) {
  if (id === view.parent?.root) return up()
  if (id === view.root && view.expanded) return layer(id, entryEdges(id), false, id, focusAction)
  if (trigger.hasAttribute('aria-busy')) return
  const {signal} = request
  trigger.setAttribute('aria-busy', 'true')
  try {
    const groups = await firstPages(id, signal)
    await Promise.all(groups.map(async group => {
      while (group.next_offset != null) await loadPage(group, signal)
    }))
    if (!signal.aborted) layer(id, uniqueEdges(neighborhood(groups)), true, id, focusAction)
  } catch {
    if (!signal.aborted) tell('关系读取失败，可重试')
  } finally {
    trigger.removeAttribute('aria-busy')
  }
}
function typeEdges(id) {
  return declarations.filter(e => e.subject === id || e.object === id)
}
function openType(id, replace = false) {
  if (!types.has(id)) { openNode(id, null, replace, true); return }
  if (view.mode === 'types' && map.graph.ids.has(id)) { choose(id, true); return }
  const next = viewOf(id, 'types')
  const edges = typeEdges(id)
  next.edges = edges.slice(0, map.preview)
  next.expanded = !!edges.length && edges.length === next.edges.length
  move(next, {replace})
}
function predicate(id) {
  const edge = declarations.find(e => e.predicate === id)
  if (!edge) { move({...view, key: null, document: {id, predicate: true}}); return }
  if (view.mode !== 'types' || !map.graph.edges.has(edgeKey(edge))) {
    const next = viewOf(edge.subject, 'types')
    next.edges = [edge]
    next.key = edgeKey(edge)
    move(next)
  } else choose(edgeKey(edge), true)
}
byId('types').onclick = () => {
  if (view.mode === 'types') return
  const current = nodes.get(view.key)?.type
  const target = types.has(current) ? current : [...types.keys()].sort((a, b) => typeEdges(b).length - typeEdges(a).length)[0]
  if (target) openType(target)
  else move(viewOf(null, 'types'))
}
byId('instances').onclick = () => {
  if (view.mode === 'instances' && !view.document) return
  const prev = historyViews.slice(0, offset).reverse().find(item => item.mode === 'instances' && !item.document)
  if (prev) move({...prev})
  else if (center) openNode(center.id)
  else move(viewOf(null))
}

async function openNode(id, rev, replace = false, asDocument = false) {
  if (!rev && !asDocument) {
    if (types.has(id)) { openType(id, replace); return }
    if (predicates.has(id)) { predicate(id); return }
    if (view.mode === 'instances' && map.graph?.ids.has(id)) { choose(id, true); return }
  }
  if (rev || asDocument) {
    move({...view, key: null, document: {id, rev}}, {replace})
    return
  }
  let detail
  if (!nodes.has(id)) {
    const signal = request.signal
    detail = read(path(id), {}, signal)
    try {
      const {entity} = await detail
      nodes.set(id, {id, name: entity.name, type: entity.type})
    } catch {
      if (signal.aborted) return
    }
  }
  const n = nodes.get(id)
  const showDocument = !n || (site.root_type && n.type !== site.root_type && !types.has(n.type)) ||
    ['source', 'evidence', 'relation_evidence', 'type', 'predicate'].includes(n.type)
  move(showDocument ? {...view, key: null, document: {id}} : viewOf(id), {replace, detail})
}

function title(kind, text, id, symbol) {
  const head = el('div', 'title', el('div', 'kind', icon(symbol), kind), el('h1', '', text), el('small', '', id === text ? '' : id))
  if (!reduced.matches) head.animate([{opacity: .35, transform: 'translateY(5px)'}, {opacity: 1, transform: 'none'}], {duration: 170, easing: 'ease-out'})
  return head
}
const typeLink = id => button('inline type', () => openType(id), icon('layers'), typeName(id))
function endpoints(e, definition) {
  const end = id => button('list-row', () => definition ? openType(id) : choose(id, true),
    icon(definition ? 'layers' : 'cube'), row(name(id), `${definition ? '类型' : typeName(node(id).type)} · ${id}`), icon('right'))
  return el('div', 'endpoints', end(e.subject), el('div', 'direction', icon('down'), edgeLabel(e)), end(e.object))
}
function constraints(panel, id) {
  const p = predicates.get(id)
  if (!p) { panel.append(note('没有关系定义')); return }
  const {domain, range, ...fields} = p.properties
  const data = section('类型约束')
  for (const [key, type] of [['定义域', domain], ['值域', range]]) {
    data.append(el('div', 'constraint', el('span', '', key), type ? typeLink(type) : '未声明'))
  }
  panel.append(data)
  if (p.description) data.append(note(p.description))
  data.append(docs.fields(without(fields, 'kind', 'value_type')))
}
function edgePanel(panel, edge) {
  const definition = view.mode === 'types'
  const kind = edge.predicate === null ? '类型继承' : definition ? '关系定义' : '实例关系'
  panel.append(title(kind, edgeLabel(edge), edge.predicate || 'extends', 'link'), endpoints(edge, definition))
  if (edge.predicate !== null) constraints(panel, edge.predicate)
  return !definition && docs.evidence(panel, edge)
}
function typePanel(panel, n, signal) {
  const parents = new Set([n.id])
  const fields = section('字段定义')
  let total = 0
  for (const id of parents) {
    const ancestor = types.get(id)
    if (!ancestor) continue
    const p = ancestor.properties
    for (const parent of p.extends || []) parents.add(parent)
    for (const [key, spec] of Object.entries(p.fields || {})) {
      const required = spec.required || p.required?.includes(key)
      const field = el('div', 'field', row(key, (spec.type || spec) + (required ? ' · 必填' : '')),
        id === n.id ? '' : typeLink(id))
      fields.append(field)
      total++
    }
  }
  if (n.description) panel.append(note(n.description))
  if (n.properties.extends?.length) panel.append(section('上位类型', ...n.properties.extends.map(typeLink)))
  if (total) panel.append(fields)
  const members = section('直接实例')
  const summary = el('small')
  members.firstChild.append(summary)
  panel.append(members)
  const {pages} = view
  async function loadMembers(page) {
    const loaded = pages.get(n.id)
    if (!page.offset && loaded) return loaded
    const result = await read('nodes', {...page, type: n.id}, signal)
    if (loaded) {
      loaded.items.push(...result.items)
      loaded.next_offset = result.next_offset
    } else pages.set(n.id, result)
    return result
  }
  const loaded = paged(members, loadMembers, hitRow, {summary, empty: '暂无直接实例'})
  const definitions = section('类型目录')
  for (const t of types.values()) definitions.append(typeLink(t.id))
  panel.append(definitions)
  if (predicates.size) {
    const list = section('关系定义')
    for (const p of predicates.values()) list.append(button('inline type', () => predicate(p.id), icon('link'), p.name))
    panel.append(list)
  }
  return loaded
}

function related(panel, id, groups, actions, signal) {
  const block = section('直接关系')
  const list = el('div')
  block.append(list)
  panel.append(block)
  async function appendPage(group, trigger) {
    trigger.disabled = true
    try {
      await loadPage(group, signal)
      fill()
    } catch {
      trigger.disabled = false
      if (!signal.aborted) tell('关系读取失败，可重试')
    }
  }
  function fill() {
    actions.replaceChildren()
    list.replaceChildren()
    const edges = uniqueEdges(groups.flatMap(page => page.items))
    const more = groups.some(page => page.next_offset != null)
    if (id === view.parent?.root) {
      actions.append(button('primary', up, icon('left'), '返回上一级'))
    } else if (more || edges.length) {
      const open = id === view.root && view.expanded
      actions.append(button(open ? 'secondary' : 'primary', event => toggle(id, event.currentTarget, event.detail === 0),
        icon(open ? 'minus' : 'open'), open ? '收起邻居' : '展开全部邻居'))
    }
    if (id === view.root && !view.expanded && view.edges.some(e => otherEnd(e, id) !== view.parent?.root)) {
      actions.append(button('secondary', event => layer(id, entryEdges(id), false, id, event.detail === 0), icon('minus'), '收起邻居'))
    }
    const locate = button('secondary', () => map.locate(id), icon('target'), '定位')
    locate.title = '定位所选'
    actions.append(locate)
    for (const direction of directions) {
      const group = groups.find(p => p.direction === direction)
      const items = edges.filter(edge => (edge.subject === id ? 'out' : 'in') === direction)
      if (!items.length && group?.next_offset == null) continue
      const outgoing = direction === 'out'
      const sub = el('div', 'group')
      sub.append(el('h3', '', outgoing ? '指向' : '来自', el('small', '', group?.next_offset == null ? `${items.length}` : `已载入 ${items.length}`)))
      for (const e of items) {
        const other = otherEnd(e, id)
        const b = button('list-row', () => pickEdge(id, e), icon(outgoing ? 'arrow' : 'incoming'), row(name(other), edgeLabel(e)), icon('right'))
        b.title = describe(e)
        sub.append(b)
      }
      if (group?.next_offset != null) {
        const load = button('more', () => appendPage(group, load), outgoing ? '继续加载出向关系' : '继续加载入向关系', icon('down'))
        sub.append(load)
      }
      list.append(sub)
    }
    if (!list.childElementCount) list.append(note('没有直接关系'))
  }
  fill()
}
function uniqueEdges(edges) {
  const seen = new Set()
  return edges.filter(edge => {
    const key = edgeKey(edge)
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}
function neighborhood(groups) {
  const [out, incoming] = groups
  if (!incoming) return out.items
  const edges = []
  for (let i = 0; i < Math.max(out.items.length, incoming.items.length); i++) {
    if (out.items[i]) edges.push(out.items[i])
    if (incoming.items[i]) edges.push(incoming.items[i])
  }
  return edges
}
async function neighbors(id, direction, offset, signal) {
  const page = await read(`${path(id)}/neighbors`, {direction, offset, limit: 50}, signal)
  for (const n of Object.values(page.nodes)) nodes.set(n.id, n)
  return page
}
async function render(signal, {restore, detail, focusAction} = {}) {
  const panel = el('div', 'reader')
  inspector.replaceChildren(panel)
  inspector.scrollTop = 0
  const {key, document: doc, root, mode} = view
  if (doc?.predicate) {
    panel.append(title('关系定义', predicates.get(doc.id).name, doc.id, 'link'))
    constraints(panel, doc.id)
  } else if (!doc && !key) {
    panel.append(title(mode === 'types' ? '类型' : '实例', site.name, '', 'network'), button('primary', search, icon('search'), '查找节点'))
    for (const p of predicates.values()) panel.append(button('list-row', () => predicate(p.id), icon('link'), p.name))
  } else if (!doc && map.graph.edges.has(key)) {
    await edgePanel(panel, map.graph.edges.get(key).edge)
  } else {
    const id = doc?.id || key
    const n = node(id)
    const definition = mode === 'types' && !doc
    const actions = el('div', 'actions')
    const info = el('div')
    const relations = el('div')
    const head = title(doc?.rev ? `固定修订 #${doc.rev}` : definition ? '类型' : typeName(n.type), n.name, n.id,
      doc ? 'book' : definition ? 'layers' : 'cube')
    if (!doc && !definition && types.has(n.type)) head.firstChild.replaceChildren(typeLink(n.type))
    panel.append(head, actions, info, relations)
    let loaded
    if (definition) {
      related(relations, id, [{items: typeEdges(id)}], actions, signal)
      loaded = typePanel(info, n, signal)
    } else {
      const adjacent = doc ? null : firstPages(id, signal)
      detail ??= read(path(id), {rev: doc?.rev}, signal)
      const [result, links] = await Promise.allSettled([detail, adjacent])
      if (signal.aborted) return
      if (result.status === 'fulfilled') {
        const data = result.value
        head.querySelector('h1').textContent = data.entity.name
        head.querySelector('small').textContent = data.entity.name === id ? `#${data.entity.rev}` : data.entity.ref
        if (doc && !doc.rev) head.firstChild.replaceChildren(icon('book'), typeName(data.entity.type))
        loaded = docs.content(info, data, doc?.rev, panel)
      } else info.append(note('未找到资料或暂时无法读取。'))
      if (!doc && links.status === 'fulfilled') {
        const groups = links.value
        if (root === id && view.expanded == null) {
          const edges = uniqueEdges(neighborhood(groups))
          if (id !== center?.id && !view.upstream) {
            const entry = edges.find(e => otherEnd(e, id) === center?.id) ||
              edges.find(e => e.object === id && e.subject !== id)
            if (entry) {
              view.parent = {...viewOf(otherEnd(entry, id)), pages: view.pages, upstream: true}
              edges.splice(edges.indexOf(entry), 1)
              edges.unshift(entry)
            }
          }
          view.edges = edges.slice(0, map.preview)
          view.expanded = !!edges.length && !groups.some(g => g.next_offset != null) && edges.length === view.edges.length
          view.camera = null
          map.draw(view, true)
        }
        related(relations, id, groups, actions, signal)
      } else if (links.status === 'rejected') relations.append(button('more', () => render(signal), '关系读取失败，重试'))
    }
    if (focusAction && document.activeElement === document.body) actions.firstElementChild?.focus()
    await loaded
  }
  if (restore && !signal.aborted) {
    inspector.querySelectorAll('details').forEach((d, i) => { d.open = !!view.opened?.[i] })
    inspector.scrollTop = view.scroll || 0
  }
}

function hitRow(n) {
  const b = button('list-row', () => {
    finder.close()
    nodes.set(n.id, n)
    openNode(n.id)
  }, icon(n.type === 'type' ? 'layers' : n.type === 'predicate' ? 'link' : 'cube'), row(n.name, `${typeName(n.type)} · ${n.id}`), icon('right'))
  if (n.snippet && n.snippet !== n.name && n.source_kind !== 'python') b.querySelector('.item').append(el('small', 'snippet', n.snippet))
  return b
}
let findRequest, timer
function results() {
  clearTimeout(timer)
  findRequest?.abort()
  findRequest = new AbortController()
  const {signal} = findRequest
  const query = {phrase: phrase.value.trim(), type: filter.value}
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
finder.onclose = () => { findRequest?.abort(); clearTimeout(timer) }
finder.onclick = e => { if (e.target === finder) finder.close() }
byId('query').onsubmit = e => { e.preventDefault(); results() }
phrase.oninput = () => { clearTimeout(timer); timer = setTimeout(results, 160) }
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
  if (e.altKey && ['ArrowLeft', 'ArrowRight'].includes(e.key)) { e.preventDefault(); travel(e.key === 'ArrowLeft' ? -1 : 1) }
}

async function start() {
  if (center) nodes.set(center.id, center)
  try {
    const catalogue = await read('types')
    for (const n of catalogue.types) {
      nodes.set(n.id, n)
      types.set(n.id, n)
      filter.add(new Option(n.name, n.id))
    }
    for (const t of types.values()) {
      for (const id of t.properties.extends || []) {
        if (types.has(id)) declarations.push({subject: t.id, predicate: null, object: id})
      }
    }
    for (const p of catalogue.predicates) {
      predicates.set(p.id, p)
      const {domain, range} = p.properties
      if (types.has(domain) && types.has(range)) declarations.push({subject: domain, predicate: p.id, object: range})
    }
  } catch { tell('类型信息暂时不可用') }
  const query = new URLSearchParams(location.search)
  const initial = query.get('node') || center?.id
  if (initial) openNode(initial, query.get('rev'), true)
  else move(viewOf(null))
}
start()
