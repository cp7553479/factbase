export const byId = id => document.getElementById(id)
const {site, base, missing, home, center: origin} = JSON.parse(byId('library').textContent)
export {site, base, missing, home, origin}
export const path = id => `nodes/${encodeURIComponent(id)}`

export async function read(resource, params = {}, signal) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) if (value != null && value !== '') query.set(key, value)
  const response = await fetch(`${base}api/${resource}?${query}`, {signal, cache: 'no-store'})
  if (!response.ok && params.live) {
    const {error, detail} = await response.json().catch(() => ({}))
    throw new Error(`读取失败（HTTP ${response.status}）：${error || detail || response.statusText}`)
  }
  if (!response.ok) throw new Error(response.status === 404 ? '未找到所选资料' : '暂时无法读取，请稍后重试')
  return response.json()
}

export function el(tag, cls = '', ...content) {
  const node = document.createElement(tag)
  if (cls) node.className = cls
  node.append(...content)
  return node
}

const symbols = {
  network: 'M5 9a3 3 0 1 0 0-6 3 3 0 1 0 0 6Zm14 6a3 3 0 1 0 0-6 3 3 0 1 0 0 6ZM6 21a3 3 0 1 0 0-6 3 3 0 1 0 0 6ZM8 7l8 4m0 2-7 4',
  layers: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  search: 'M17.5 10.5a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM16 16l5 5',
  left: 'm14.5 5-7 7 7 7', right: 'm9.5 5 7 7-7 7', close: 'm6 6 12 12M6 18 18 6',
  down: 'M5 9l7 7 7-7', up: 'M12 19V5m-6 6 6-6 6 6',
  plus: 'M5 12h14M12 5v14', minus: 'M5 12h14', fit: 'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  target: 'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM12 1v3m11 8h-3M12 23v-3M1 12h3',
  cube: 'm12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10',
  book: 'M12 6a16 16 0 0 0-10-2v15c4-1 7 0 10 1 3-1 6-2 10-1V4a16 16 0 0 0-10 2v14',
  arrow: 'M3 12h18m-6-6 6 6-6 6', incoming: 'M21 12H3m6-6-6 6 6 6',
  link: 'M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-2 2m2 6a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2',
  external: 'M14 4h6v6m0-6-9 9m-1-8H5v14h14v-5',
  open: 'M12 9v6M6 9a3 3 0 1 0 0-6 3 3 0 1 0 0 6Zm12 12a3 3 0 1 0 0-6 3 3 0 1 0 0 6ZM6 9v9h9M15 6h6m-3-3v6',
  sun: 'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19',
  moon: 'M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z',
  theme: 'M12 3a9 9 0 1 0 0 18Zm0 0a9 9 0 0 1 0 18',
}

export function icon(key) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('viewBox', '0 0 24 24')
  svg.setAttribute('aria-hidden', 'true')
  const p = document.createElementNS(svg.namespaceURI, 'path')
  p.setAttribute('d', symbols[key])
  svg.append(p)
  return svg
}

export function button(cls, action, ...label) {
  const b = el('button', cls, ...label)
  b.onclick = action
  return b
}
export const note = text => el('p', 'note', text)
const heading = text => el('h2', '', text)
export const section = (title, ...content) => el('section', 'block', heading(title), ...content)
export const row = (name, meta) => el('span', 'item', el('b', '', name), el('small', '', meta))
export const without = (object, ...keys) => Object.fromEntries(Object.entries(object || {}).filter(([key]) => !keys.includes(key)))

export function paged(parent, load, render, {empty = '未提供', limit = 12, summary} = {}) {
  const footer = el('div', 'page-end')
  parent.append(footer)
  let count = 0
  async function more(offset) {
    footer.replaceChildren(note('读取中…'))
    let page
    try {
      page = await load({offset, limit})
    } catch (error) {
      if (error.name !== 'AbortError') footer.replaceChildren(note(error.message))
      return
    }
    count += page.items.length
    for (const item of page.items) footer.before(render(item))
    if (summary) summary.textContent = page.total == null ? `已载入 ${count} 项` : `共 ${page.total} 项`
    footer.replaceChildren()
    if (page.next_offset != null) footer.append(button('more', () => more(page.next_offset), '继续加载', icon('down')))
    else if (!count) {
      if (page.unindexed?.length) footer.append(note(`有 ${page.unindexed.length} 项尚未索引，结果可能不全。`))
      else if (empty) footer.append(note(empty))
      else parent.remove()
    }
    if (page.missing?.length) footer.append(note(`未找到 ${page.missing.join('、')}`))
  }
  return more(0)
}

const REF = /^(?:factbase:\/\/|@)?([^#]+)#(\d+)$/

/** The documents of the selected node; `links` are the page addresses, by ID, that the server sends with each payload for the nodes it names. */
export function documents(open) {
  const pinned = (id, rev, links) => button('inline source', () => open(id, rev, links[id]), icon('book'), `${id} #${rev}`)
  function value(v, key, links) {
    if (v === null || v === undefined) return el('span', 'muted', '空值')
    if (key === 'source_ref' && typeof v === 'string') {
      const ref = REF.exec(v)
      if (ref) return pinned(ref[1], Number(ref[2]), links)
    }
    if (Array.isArray(v)) {
      if (!v.length) return el('span', 'muted', '空列表')
      if (v.every(x => typeof x === 'string')) return v.join('、')
      return el('ol', 'sequence', ...v.map(x => el('li', '', value(x, key, links))))
    }
    if (typeof v === 'object') return fields(v, links)
    if (typeof v === 'string' && /^https?:\/\//i.test(v)) {
      const link = el('a', 'external', v, icon('external'))
      link.target = '_blank'
      link.rel = 'noopener noreferrer'
      link.href = v
      return link
    }
    return v === '' ? el('span', 'muted', '空字符串') : String(v)
  }
  function fields(obj, links) {
    const list = el('dl', 'fields')
    for (const [key, v] of Object.entries(obj)) {
      const content = key === 'source' && typeof v === 'string' && obj.source_rev ? pinned(v, obj.source_rev, links) : value(v, key, links)
      list.append(el('dt', '', key), el('dd', '', content))
    }
    return list
  }
  function provenance(cards, links) {
    const list = el('div', 'sources')
    for (const card of cards) {
      const {id, rev, 'rdfs:label': name, locator, note: remark, properties, 'dcterms:references': sources} = card
      const info = el('details', 'source-card', el('summary', '', icon('book'), el('b', '', name ?? id), el('small', '', `${id} #${rev}`), icon('down')))
      list.append(info)
      if (name == null) { info.append(note('未找到引用目标')); continue }
      info.append(button('inline source', () => open(id, rev, links[id]), '查看引用记录', icon('right')))
      if (locator) info.append(heading('来源定位'), fields(locator, links))
      if (remark) info.append(note(remark))
      if (Object.keys(properties).length) info.append(fields(properties, links))
      if (sources.length) info.append(heading('引用的来源'), el('dl', 'fields', ...sources.flatMap(source => [el('dt', '', source['rdfs:label'] ?? source.id), el('dd', '', pinned(source.id, source.rev, links))])))
    }
    return list
  }
  function scrollTable(table) {
    const viewport = el('div', 'table-scroll')
    viewport.tabIndex = 0
    viewport.setAttribute('role', 'region')
    viewport.setAttribute('aria-label', '表格，可滚动')
    table.replaceWith(viewport)
    viewport.append(table)
    return viewport
  }
  function table(data, links) {
    const {rows, ...extra} = data
    const list = el('div', 'data', fields(extra, links))
    if (!rows?.length) { list.append(note('没有数据行')); return list }
    const keys = [...new Set(rows.flatMap(r => Object.keys(r)))]
    const head = el('tr', '', ...keys.map(k => el('th', '', k)))
    const body = el('tbody')
    for (const r of rows) body.append(el('tr', '', ...keys.map(k => el('td', '', Object.hasOwn(r, k) ? value(r[k], k, links) : '—'))))
    list.append(scrollTable(el('table', '', el('thead', '', head), body)))
    return list
  }
  let live
  function select(id) {
    if (live?.id !== id) live = null
  }
  function liveData(id, links) {
    const result = el('div')
    const refresh = button('primary', load, '刷新数据')
    async function load() {
      refresh.disabled = true
      result.replaceChildren(note('读取中…'))
      try {
        const response = await read(path(id), {live: true})
        result.replaceChildren(table(response.data, {...links, ...response.links}))
      } catch (error) {
        result.replaceChildren(note(error.message))
      } finally { refresh.disabled = false }
    }
    load()
    return section('数据', refresh, result)
  }
  function content(panel, data, rev, annotations) {
    const {entity, provenance: {meta}, html, links, 'dcterms:references': references, properties} = data
    const {id, 'rdf:type': type, content} = entity
    const python = content.format === 'py'
    const record = content.value_type === 'record'
    const {'rdfs:comment': description, ...details} = properties
    if (typeof description === 'string') panel.append(el('p', 'intro', description))
    if (Object.keys(details).length) panel.append(section(record ? '属性' : '登记信息', fields(details, links)))
    if (python && !rev && site.live_types.includes(type)) {
      live ??= {id, panel: liveData(id, links)}
      panel.append(live.panel)
    }
    if (!python && !record && content.value != null) {
      const body = el('article', 'body')
      if (content.format === 'markdown' && html) {
        body.innerHTML = html
        body.querySelectorAll('table').forEach(scrollTable)
        body.onclick = e => {
          const link = e.target.closest('a[data-ref]')
          if (!link || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
          e.preventDefault()
          open(link.dataset.ref, null, link.getAttribute('href').slice(base.length))
        }
      } else body.append(value(content.value, '', links))
      panel.append(section('正文', body))
    }
    const cards = references.filter(card => card.id !== id || card.rev !== entity.rev)
    if (cards.length) annotations.append(section('批注', provenance(cards, links)))
    if (rev) return
    return Promise.all([['out', '正文引用'], ['in', '引用此节点的正文']].map(([direction, title]) => {
      const box = section(title)
      panel.append(box)
      return paged(box, page => read(`${path(id)}/cite`, {...page, direction}),
        ref => ref.rev == null ? el('div', 'list-row', icon('book'), row(ref.id, '未找到引用目标'))
          : button('list-row', () => open(ref.id, null, ref.href), icon('book'), row(ref['rdfs:label'], ref.id), icon('right')),
        {empty: null})
    }))
  }
  function evidence(panel, edge) {
    const list = section('批注')
    panel.append(list)
    return paged(list, page => read('relations/evidence', {...edge, ...page}), item => {
      const record = el('div', 'record', el('h3', '', item['rdfs:label']), el('small', '', item.ref))
      const props = without(item.properties, 'subject', 'predicate', 'object', 'value_type')
      record.append(fields(props, item.links), provenance(item['dcterms:references'], item.links))
      return record
    }, {empty: null})
  }
  return {select, content, evidence, fields}
}
