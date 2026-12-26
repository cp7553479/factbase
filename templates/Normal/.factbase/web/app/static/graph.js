export const edgeKey = e => JSON.stringify([e.subject, e.predicate, e.object])
export const otherEnd = (e, id) => e.subject === id ? e.object : e.subject

const TAU = Math.PI * 2
export const GAP = 168
const CLEAR = 80
const SLIVER = .2
export const NAME = 40 / GAP
export const DETAIL = 92 / GAP
const DOT = 5
const ARROW = 9
const REACH = 16
const MARGIN = 120
const ROOM = 60
const polar = (r, a) => ({x: r * Math.cos(a), y: r * Math.sin(a)})
const later = (a, b) => a < b ? -1 : a > b ? 1 : 0
const lerp = (p, q, t) => ({x: p.x + (q.x - p.x) * t, y: p.y + (q.y - p.y) * t})
const round = p => `${p.x} ${p.y}`
const clamp = k => Math.min(6, Math.max(.03, k))
const el = (tag, text) => { const node = document.createElement(tag); node.textContent = text; return node }

function piece(a, c, b, t1, t2) {
  const ab = lerp(a, c, t2), end = lerp(ab, lerp(c, b, t2), t2), s = t1 / t2
  return [lerp(lerp(a, ab, s), lerp(ab, end, s), s), lerp(ab, end, s), end]
}

function boxes() {
  const cells = new Map(), size = 48
  const overlap = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top
  const cellsOf = box => {
    const found = []
    for (let x = Math.floor(box.left / size); x <= Math.floor(box.right / size); x++)
      for (let y = Math.floor(box.top / size); y <= Math.floor(box.bottom / size); y++) found.push(`${x},${y}`)
    return found
  }
  return {
    hits: box => cellsOf(box).some(at => (cells.get(at) || []).some(other => overlap(box, other))),
    add: box => cellsOf(box).forEach(at => cells.set(at, [...cells.get(at) || [], box])),
  }
}

export function graph({center, open}, edgesOf) {
  /** The stars and relations of a view: every relation of an expanded star, each once, and both of its ends. */
  const ids = new Set(center ? [center] : [])
  const edges = new Map()
  for (const id of open) {
    for (const edge of edgesOf(id)) {
      ids.add(edge.subject)
      ids.add(edge.object)
      edges.set(edgeKey(edge), edge)
    }
  }
  return {ids, edges}
}

export function place({center, open}, edges, star) {
  /** Where each star stands: a pure function of the center and the ordered expansions, so a star never moves once placed.

  The neighbors of the center fill radial wedges, one per type, by size and name; the new neighbors of an expansion
  take the nearest free spots around it, outward first, in the order of their type and name.
  */
  const spots = new Map(), cells = new Map(), wedges = []
  let inner = GAP
  const put = (id, p) => {
    spots.set(id, p)
    const cell = `${Math.floor(p.x / GAP)},${Math.floor(p.y / GAP)}`
    cells.set(cell, [...cells.get(cell) || [], p])
  }
  const clear = p => {
    const cx = Math.floor(p.x / GAP), cy = Math.floor(p.y / GAP)
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
      for (const q of cells.get(`${cx + dx},${cy + dy}`) || []) if (Math.hypot(p.x - q.x, p.y - q.y) < CLEAR) return false
    }
    return true
  }
  const byName = (a, b) => later(star(a).name, star(b).name) || later(a, b)
  const burst = ids => {
    const groups = new Map()
    for (const id of ids) groups.set(star(id).type, [...groups.get(star(id).type) || [], id])
    const found = [...groups].map(([type, members]) => ({type, ids: members})).sort((a, b) => b.ids.length - a.ids.length || later(a.type, b.type))
    const span = w => Math.max(w.ids.length / ids.length, SLIVER / TAU)
    const share = found.reduce((sum, w) => sum + span(w), 0)
    inner = GAP * (1 + Math.min(3, Math.sqrt(ids.length) / 5.4))
    let at = -Math.PI / 2 - span(found[0]) / share * Math.PI
    for (const w of found) {
      w.span = span(w) / share * TAU
      w.at = at
      for (let ring = 0, done = 0; done < w.ids.length; ring++) {
        w.r = inner + ring * GAP
        const count = Math.min(Math.floor(w.span * w.r / GAP), w.ids.length - done)
        w.ids.slice(done, done + count).forEach((id, k) => put(id, polar(w.r, at + (k + .5) * w.span / count)))
        done += count
      }
      wedges.push(w)
      at += w.span
    }
  }
  const bloom = (ids, host) => {
    const out = Math.atan2(host.y, host.x)
    for (const id of ids) {
      for (let ring = 1; ; ring++) {
        const count = 6 * ring
        const spot = Array.from({length: count}, (_, step) => polar(ring * GAP, out + (step % 2 ? -1 : 1) * Math.ceil(step / 2) * TAU / count))
          .map(p => ({x: host.x + p.x, y: host.y + p.y}))
          .find(p => Math.hypot(p.x, p.y) >= inner && clear(p))
        if (spot) { put(id, spot); break }
      }
    }
  }
  if (center) {
    put(center, {x: 0, y: 0})
    open.forEach((host, order) => {
      const fresh = new Set()
      for (const edge of edges.values()) {
        if (edge.subject !== host && edge.object !== host) continue
        for (const end of [edge.subject, edge.object]) if (!spots.has(end)) fresh.add(end)
      }
      const ids = [...fresh].sort((a, b) => later(star(a).type, star(b).type) || byName(a, b))
      if (order) bloom(ids, spots.get(host))
      else if (ids.length) burst(ids)
    })
  }
  return {spots, wedges}
}

/** The star map of one view at a time: stars in radial clusters, relations as arrows, pan and zoom, names by zoom. */
export function canvas({star, tone, describe, edgesOf, select, toggle, up, recenter, moved}) {
  const stage = document.getElementById('stage'), links = document.getElementById('links'), world = document.getElementById('world'),
    layer = document.getElementById('labels'), sheet = document.getElementById('stars'), tip = document.getElementById('tip'),
    out = document.getElementById('count'), scale = document.getElementById('scale')
  const svg = name => document.createElementNS(links.namespaceURI, name)
  const reduce = matchMedia('(prefers-reduced-motion: reduce)')
  const font = getComputedStyle(document.body).fontFamily
  const measure = document.createElement('canvas').getContext('2d')
  const widths = new Map()
  const width = (text, css) => {
    const at = css + text
    if (!widths.has(at)) { measure.font = css.replace('F', font); widths.set(at, measure.measureText(text).width) }
    return widths.get(at)
  }
  const MID = '600 12.5px F', BOLD = '650 13.5px F', SMALL = '500 11px F', KIND = '650 12px F', TITLE = '700 15px F', CAPTION = '500 12px F'
  const trace = svg('path')
  trace.setAttribute('class', 'trace')
  links.append(trace)
  const stars = new Map(), lines = new Map(), kinds = new Map(), marks = new Map()
  let view, map, order = [], ancestors = new Set(), camera = {x: 0, y: 0, k: 1}, hover, flight = 0, sized = ''

  const middle = () => ({x: stage.clientWidth / 2, y: stage.clientHeight / 2})
  const name = id => star(id).name

  function create(id) {
    const root = el('div'), tag = el('span'), branch = el('button')
    root.className = 'star'
    root.dataset.id = id
    root.tabIndex = 0
    root.setAttribute('role', 'button')
    tag.className = 'tag'
    branch.className = 'branch'
    branch.tabIndex = -1
    branch.onclick = e => { e.stopPropagation(); ancestors.has(id) ? up(id) : toggle(id, branch) }
    root.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); select(id) } }
    root.append(tag, branch)
    sheet.append(root)
    return {root, tag, branch}
  }

  /** The label a star shows at a zoom level, in stage pixels; the sizes are those of the stylesheet. */
  function box(id, level, p) {
    const {name, meta} = star(id)
    if (id === view.center) {
      const wide = Math.min(Math.max(width(name, TITLE), width(meta, CAPTION)) + 23, 230)
      return {left: p.x - wide / 2, right: p.x + wide / 2, bottom: p.y - 16, top: p.y - 16 - (width(name, TITLE) > wide - 23 ? 72 : 51)}
    }
    const full = level === 'full'
    const w = full ? Math.min(Math.max(width(name, BOLD), width(meta, SMALL)) + 20, 196) : Math.min(width(name, MID) + 18, 168)
    const h = full ? (width(name, BOLD) > w - 20 ? 56 : 39) : 24
    const left = (stars.get(id).root.dataset.side === 'left') !== stars.get(id).flip ? p.x - 11 - w : p.x + 11
    return {left, right: left + w, top: p.y - h / 2, bottom: p.y + h / 2}
  }

  function state(item, id) {
    const value = id === view.center ? null : ancestors.has(id) ? 'up' : view.open.includes(id) ? 'on' : 'off'
    item.branch.hidden = value === null
    if (value === null || item.state === value) return
    item.state = value
    item.branch.dataset.state = value
    item.branch.textContent = {up: '↑', on: '−', off: '+'}[value]
    item.branch.setAttribute('aria-expanded', value !== 'off')
    item.branch.setAttribute('aria-label', `${{up: '返回上一层', on: '收起邻居', off: '展开邻居'}[value]}：${name(id)}`)
  }

  function draw(next, reveal = false) {
    view = next
    const {ids, edges} = graph(view, edgesOf)
    const degree = new Map()
    for (const edge of edges.values()) for (const end of [edge.subject, edge.object]) degree.set(end, (degree.get(end) || 0) + 1)
    map = {...place(view, edges, star), ids, edges, degree}
    map.trace = view.trail.map((step, index) => [step.id, view.trail[index + 1]?.id ?? view.center]).filter(([from, to]) => ids.has(from) && ids.has(to))
    ancestors = new Set(view.trail.map(step => step.id))
    const afar = id => Math.hypot(map.spots.get(id).x, map.spots.get(id).y)
    const shared = new Map()
    for (const id of ids) shared.set(name(id), (shared.get(name(id)) || 0) + 1)
    order = [...ids].sort((a, b) => rank(a) - rank(b) || later(name(a), name(b)) || later(a, b))
    for (const [id, item] of stars) if (!ids.has(id)) { item.root.remove(); stars.delete(id) }
    for (const [id, p] of map.spots) {
      if (!stars.has(id)) stars.set(id, create(id))
      const item = stars.get(id), {meta, type} = star(id)
      item.root.style.setProperty('--x', `${p.x}px`)
      item.root.style.setProperty('--y', `${p.y}px`)
      item.root.style.setProperty('--hue', tone(type).hue)
      item.root.style.setProperty('--light', `${tone(type).light}%`)
      item.root.dataset.side = id === view.center ? 'middle' : p.x < -1 ? 'left' : 'right'
      for (const [key, value] of [['middle', id === view.center], ['ancestor', ancestors.has(id)], ['open', view.open.includes(id)]]) item.root.classList.toggle(key, value)
      item.root.setAttribute('aria-label', name(id))
      item.tag.replaceChildren(el('b', name(id)), el('small', shared.get(name(id)) > 1 ? `${meta} · ${id}` : meta))
      state(item, id)
    }
    const pairs = new Map()
    for (const edge of edges.values()) {
      const key = JSON.stringify([edge.subject, edge.object].sort())
      pairs.set(key, [...pairs.get(key) || [], edgeKey(edge)])
    }
    for (const [key, item] of lines) if (!edges.has(key)) { item.group.remove(); marks.get(key)?.remove(); marks.delete(key); lines.delete(key) }
    for (const [key, edge] of edges) {
      let item = lines.get(key)
      if (!item) {
        const group = svg('g'), stroke = svg('path'), arrow = svg('path')
        stroke.setAttribute('class', 'stroke')
        arrow.setAttribute('class', 'arrow')
        arrow.setAttribute('d', 'M1 0-8-4.5-6.5 0-8 4.5Z')
        group.append(stroke, arrow)
        links.insertBefore(group, trace)
        item = {group, stroke, arrow, edge}
        lines.set(key, item)
      }
      const pair = pairs.get(JSON.stringify([edge.subject, edge.object].sort()))
      item.bend = edge.subject === edge.object ? 0 : (pair.indexOf(key) - (pair.length - 1) / 2) * 16
      item.label = edge.predicate === null ? '继承' : name(edge.predicate)
      const leaf = afar(edge.subject) < afar(edge.object) ? edge.object : edge.subject, {hue, light} = tone(star(leaf).type)
      item.group.style.setProperty('--hue', hue)
      item.group.style.setProperty('--light', `${light}%`)
    }
    for (const [type, item] of kinds) if (!map.wedges.some(w => w.type === type)) { item.root.remove(); kinds.delete(type) }
    for (const w of map.wedges) {
      let item = kinds.get(w.type)
      if (!item) {
        item = {root: el('div'), text: el('span')}
        item.root.className = 'cluster'
        item.root.append(item.text)
        layer.append(item.root)
        kinds.set(w.type, item)
      }
      item.wide = width(tone(w.type).name, KIND) + width(String(w.ids.length), SMALL) + 30
      item.root.style.setProperty('--hue', tone(w.type).hue)
      item.root.style.setProperty('--light', `${tone(w.type).light}%`)
      item.text.replaceChildren(el('b', tone(w.type).name), el('small', w.ids.length))
    }
    out.textContent = `${ids.size} 个节点 · ${edges.size} 条${view.rev ? '当前' : ''}关系`
    cancelAnimationFrame(flight)
    if (view.camera) {
      if (fits(view.camera)) settle({...view.camera})
      else {
        const k = Math.min(view.camera.k, zoomOf(extents(), ROOM)), widen = {x: view.camera.x * k / view.camera.k, y: view.camera.y * k / view.camera.k, k}
        travel(fits(widen) ? widen : frame())
      }
    } else reveal ? travel(frame(), false) : settle(frame())
    light()
  }

  /** Stars in the middle first, then the expanded ones, then the rest by how much they are connected. */
  const rank = id => id === view.center ? 0 : view.open.includes(id) ? 1 : 1000 - map.degree.get(id)

  function refresh() {
    const {x, y, k} = camera, mid = middle(), level = k < NAME ? 'none' : k < DETAIL ? 'name' : 'full'
    const on = p => ({x: mid.x + x + p.x * k, y: mid.y + y + p.y * k})
    world.style.transform = `translate(${mid.x + x}px, ${mid.y + y}px) scale(${k})`
    world.style.setProperty('--ink', 1 / k)
    world.dataset.level = links.dataset.level = level
    scale.textContent = `${Math.round(k * 100)}%`
    sized = `${stage.clientWidth}x${stage.clientHeight}`
    for (const [key, item] of lines) {
      const a = on(map.spots.get(item.edge.subject)), b = on(map.spots.get(item.edge.object))
      if (item.edge.subject === item.edge.object) {
        item.stroke.setAttribute('d', `M${a.x - 4} ${a.y - 5}C${a.x - 9} ${a.y - 30},${a.x + 28} ${a.y - 30},${a.x + 6} ${a.y - 6}`)
        item.arrow.setAttribute('transform', `translate(${a.x + 6} ${a.y - 6}) rotate(${Math.atan2(24, -22) * 180 / Math.PI})`)
        item.curve = [{x: a.x - 4, y: a.y - 5}, {x: a.x + 9, y: a.y - 30}, {x: a.x + 6, y: a.y - 6}]
        item.mid = {x: a.x + 9, y: a.y - 26}
      } else {
        const dx = b.x - a.x, dy = b.y - a.y, length = Math.hypot(dx, dy) || 1
        const c = {x: (a.x + b.x) / 2 - dy / length * item.bend * 2, y: (a.y + b.y) / 2 + dx / length * item.bend * 2}
        const [p0, p1, p2] = piece(a, c, b, Math.min(.45, (DOT + 3) / length), 1 - Math.min(.45, (DOT + 5 + ARROW) / length))
        item.stroke.setAttribute('d', item.bend ? `M${round(p0)}Q${round(p1)} ${round(p2)}` : `M${round(p0)}L${round(p2)}`)
        item.arrow.setAttribute('transform', `translate(${round(p2)}) rotate(${Math.atan2(p2.y - p1.y, p2.x - p1.x) * 180 / Math.PI})`)
        item.curve = [p0, p1, p2]
        item.mid = {x: (p0.x + 2 * p1.x + p2.x) / 4, y: (p0.y + 2 * p1.y + p2.y) / 4}
      }
    }
    trace.setAttribute('d', map.trace.map(([from, to]) => { const p = on(map.spots.get(from)), q = on(map.spots.get(to)); return `M${round(p)}L${round(q)}` }).join(''))
    distribute(on, level)
  }

  /** Names by zoom: cluster names at any zoom, then star names and types as room allows, then relation names; what is hovered or selected is always complete. */
  function distribute(on, level) {
    const {x, y, k} = camera, mid = middle()
    const back = p => ({x: (p.x - mid.x - x) / k, y: (p.y - mid.y - y) / k})
    const taken = boxes(), at = id => on(map.spots.get(id)), {clientWidth: wide, clientHeight: high} = stage
    const within = b => b.left >= 4 && b.top >= 4 && b.right <= wide - 4 && b.bottom <= high - 4
    for (const [id, p] of map.spots) {
      const s = on(p), side = stars.get(id).root.dataset.side
      taken.add({left: s.x - 7, right: s.x + 7, top: s.y - 7, bottom: s.y + 7})
      if (level === 'full' && side !== 'middle') {
        const [left, right] = side === 'left' ? [s.x + 12, s.x + 36] : [s.x - 36, s.x - 12]
        taken.add({left, right, top: s.y - 12, bottom: s.y + 12})
      }
    }
    const {along} = lit()
    const pin = new Set([view.center, view.key, hover?.node].filter(id => map.ids.has(id)))
    for (const id of pin) {
      const item = stars.get(id)
      item.root.dataset.level = 'full'
      const first = box(id, 'full', at(id))
      if (id === view.center) { taken.add(first); continue }
      /** A name that would run off the stage moves to the other side of its star. */
      item.flip = first.left < 4 || first.right > wide - 4
      item.tag.style.left = (item.root.dataset.side === 'left') !== item.flip ? 'auto' : '11px'
      item.tag.style.right = (item.root.dataset.side === 'left') !== item.flip ? '11px' : 'auto'
      taken.add(item.flip ? box(id, 'full', at(id)) : first)
    }
    const heart = on({x: 0, y: 0})
    for (const w of map.wedges) {
      const item = kinds.get(w.type), anchor = on(polar(w.r + GAP * .55, w.at + w.span / 2))
      const span = Math.hypot(anchor.x - heart.x, anchor.y - heart.y) || 1
      let shown = false
      for (let tier = 0; tier < 6 && !shown; tier++) {
        const p = {x: anchor.x + (anchor.x - heart.x) / span * tier * 28, y: anchor.y + (anchor.y - heart.y) / span * tier * 28}
        const spot = {left: p.x - item.wide / 2, right: p.x + item.wide / 2, top: p.y - 12, bottom: p.y + 12}
        if (taken.hits(spot) || !within(spot)) continue
        taken.add(spot)
        shown = true
        const q = back(p)
        item.root.style.setProperty('--x', `${q.x}px`)
        item.root.style.setProperty('--y', `${q.y}px`)
      }
      item.root.hidden = !shown
    }
    for (const id of order) {
      if (pin.has(id)) continue
      const item = stars.get(id)
      item.flip = false
      item.tag.style.left = item.tag.style.right = ''
      let value = 'none'
      if (level !== 'none') for (const option of level === 'full' ? ['full', 'name'] : ['name']) {
        const spot = box(id, option, at(id))
        if (taken.hits(spot) || !within(spot)) continue
        taken.add(spot)
        value = option
        break
      }
      if (item.root.dataset.level !== value) item.root.dataset.level = value
    }
    const shown = new Set()
    for (const key of level === 'none' ? [] : level === 'full' ? map.edges.keys() : along) {
      const item = lines.get(key), text = item.label, size = width(text, SMALL) + 16
      let mark = marks.get(key)
      if (!mark) {
        mark = el('div')
        mark.className = 'relation'
        mark.hidden = true
        mark.append(el('span'))
        layer.append(mark)
        marks.set(key, mark)
      }
      mark.firstChild.textContent = text
      const spot = {left: item.mid.x - size / 2, right: item.mid.x + size / 2, top: item.mid.y - 9, bottom: item.mid.y + 9}
      if (taken.hits(spot) || !within(spot)) continue
      taken.add(spot)
      const q = back(item.mid)
      mark.style.setProperty('--x', `${q.x}px`)
      mark.style.setProperty('--y', `${q.y}px`)
      mark.hidden = false
      shown.add(key)
    }
    for (const [key, mark] of marks) if (!shown.has(key)) mark.hidden = true
  }

  /** What the hover or the selection lights up: nothing while only the center of the star is selected. */
  function lit() {
    const focus = hover?.node ?? hover?.edge ?? view.key, near = new Set(), along = new Set()
    if (focus != null && (hover || focus !== view.center)) {
      if (map.ids.has(focus)) {
        near.add(focus)
        for (const [key, edge] of map.edges) if (edge.subject === focus || edge.object === focus) { along.add(key); near.add(edge.subject); near.add(edge.object) }
      } else if (map.edges.has(focus)) {
        const {subject, object} = map.edges.get(focus)
        along.add(focus)
        near.add(subject)
        near.add(object)
      }
    }
    return {on: near.size > 0, near, along}
  }

  function light() {
    const {on, near, along} = lit()
    for (const [id, item] of stars) {
      for (const [key, value] of [['near', near.has(id)], ['far', on && !near.has(id)], ['picked', id === view.key], ['hover', id === hover?.node]]) item.root.classList.toggle(key, value)
      item.root.setAttribute('aria-pressed', id === view.key)
    }
    for (const [key, item] of lines) for (const [flag, value] of [['near', along.has(key)], ['far', on && !along.has(key)], ['picked', key === view.key]]) item.group.classList.toggle(flag, value)
    refresh()
  }

  function extents() {
    let left = Infinity, right = -Infinity, top = Infinity, bottom = -Infinity
    for (const p of map.spots.values()) { left = Math.min(left, p.x); right = Math.max(right, p.x); top = Math.min(top, p.y); bottom = Math.max(bottom, p.y) }
    return {left, right, top, bottom}
  }
  /** The greatest zoom at which the stars fit the stage, less the room on each side. */
  const zoomOf = (b, room) => map.spots.size ? Math.min((stage.clientWidth - 2 * room) / Math.max(b.right - b.left, 1), (stage.clientHeight - 2 * room) / Math.max(b.bottom - b.top, 1)) : 1
  const inside = (target, room) => {
    const b = extents(), mid = middle()
    return mid.x + target.x + b.left * target.k >= room && mid.x + target.x + b.right * target.k <= stage.clientWidth - room && mid.y + target.y + b.top * target.k >= room && mid.y + target.y + b.bottom * target.k <= stage.clientHeight - room
  }
  const fits = target => inside(target, ROOM)

  function frame() {
    const b = extents(), k = Math.min(1.5, zoomOf(b, MARGIN / 2))
    return {x: -(b.left + b.right) / 2 * k, y: -(b.top + b.bottom) / 2 * k, k}
  }

  function settle(target) { camera = target; refresh() }

  function travel(target, keep = true) {
    cancelAnimationFrame(flight)
    if (reduce.matches) { settle(target); return keep && (view.camera = target, moved()) }
    const from = camera, start = performance.now()
    const step = now => {
      const t = Math.min(1, (now - start) / 320), ease = 1 - (1 - t) ** 3
      settle({x: from.x + (target.x - from.x) * ease, y: from.y + (target.y - from.y) * ease, k: from.k * (target.k / from.k) ** ease})
      if (t < 1) flight = requestAnimationFrame(step)
      else if (keep) { view.camera = target; moved() }
    }
    flight = requestAnimationFrame(step)
  }

  function user(next) { cancelAnimationFrame(flight); view.camera = next; settle(next); moved() }

  function zoom(factor, from = middle()) {
    if (!map) return
    const mid = middle(), k = clamp(camera.k * factor), ratio = k / camera.k
    user({x: from.x - mid.x - (from.x - mid.x - camera.x) * ratio, y: from.y - mid.y - (from.y - mid.y - camera.y) * ratio, k})
  }

  function locate(id = view.key ?? view.center, force = true) {
    if (!map) return
    const edge = map.edges.get(id), p = edge ? {x: (map.spots.get(edge.subject).x + map.spots.get(edge.object).x) / 2, y: (map.spots.get(edge.subject).y + map.spots.get(edge.object).y) / 2} : map.spots.get(id)
    if (!p) return
    const k = force ? Math.max(DETAIL * 1.2, camera.k) : camera.k
    const room = axis => middle()[axis] - MARGIN / 2
    travel({k, x: Math.abs(p.x * k + camera.x) > room('x') ? -p.x * k : camera.x, y: Math.abs(p.y * k + camera.y) > room('y') ? -p.y * k : camera.y})
  }

  function pick(p) {
    const mid = middle(), {x, y, k} = camera, at = id => ({x: mid.x + x + map.spots.get(id).x * k, y: mid.y + y + map.spots.get(id).y * k})
    let best = null, distance = REACH
    for (const [id, spot] of map.spots) {
      const d = Math.hypot(mid.x + x + spot.x * k - p.x, mid.y + y + spot.y * k - p.y)
      if (d < distance) { distance = d; best = {node: id} }
    }
    if (!best) for (const id of order) {
      const level = stars.get(id).root.dataset.level
      if (level === 'none') continue
      const b = box(id, level, at(id))
      if (p.x >= b.left && p.x <= b.right && p.y >= b.top && p.y <= b.bottom) { best = {node: id}; break }
    }
    if (best) return best
    distance = 7
    for (const [key, item] of lines) {
      const [a, c, b] = item.curve
      for (let t = 0; t <= 1; t += 1 / 12) {
        const u = 1 - t, d = Math.hypot(u * u * a.x + 2 * u * t * c.x + t * t * b.x - p.x, u * u * a.y + 2 * u * t * c.y + t * t * b.y - p.y)
        if (d < distance) { distance = d; best = {edge: key} }
      }
    }
    return best
  }

  /** The pointer over the control of a star keeps that star hovered, whatever star lies nearest. */
  function glance(p, held) {
    const found = held ? {node: held} : map ? pick(p) : null
    if ((found?.node || found?.edge) !== (hover?.node || hover?.edge)) { hover = found; light() }
    if (!found) { tip.hidden = true; return }
    const edge = map.edges.get(found.edge)
    tip.replaceChildren(el('b', found.node ? name(found.node) : describe(edge)), el('small', found.node ? `${star(found.node).meta} · ${found.node}` : ''))
    tip.hidden = false
    tip.style.transform = `translate(${Math.max(8, Math.min(p.x + 18, stage.clientWidth - tip.offsetWidth - 8))}px, ${Math.max(8, Math.min(p.y + 22, stage.clientHeight - tip.offsetHeight - 8))}px)`
  }

  const pointers = new Map()
  const relative = e => ({x: e.clientX - stage.getBoundingClientRect().left, y: e.clientY - stage.getBoundingClientRect().top})
  const span = points => Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y)
  const heart = points => ({x: (points[0].x + points[1].x) / 2, y: (points[0].y + points[1].y) / 2})
  let dragged = false, last = null
  stage.onpointerdown = e => {
    if (!map || e.button !== 0 || e.target.closest('.branch')) return
    pointers.set(e.pointerId, relative(e))
    dragged = false
  }
  stage.onpointermove = e => {
    const p = relative(e)
    if (!pointers.has(e.pointerId)) return void (e.pointerType === 'mouse' && glance(p, e.target.closest('.star')?.dataset.id))
    const before = [...pointers.values()]
    pointers.set(e.pointerId, p)
    const after = [...pointers.values()]
    if (before.length === 1) {
      user({x: camera.x + after[0].x - before[0].x, y: camera.y + after[0].y - before[0].y, k: camera.k})
      dragged ||= Math.hypot(after[0].x - before[0].x, after[0].y - before[0].y) > 3
    } else {
      const a = heart(before), b = heart(after), k = clamp(camera.k * span(after) / span(before))
      user({x: camera.x + (b.x - a.x) + (a.x - middle().x - camera.x) * (k / camera.k - 1), y: camera.y + (b.y - a.y) + (a.y - middle().y - camera.y) * (k / camera.k - 1), k})
      dragged = true
    }
    stage.setPointerCapture(e.pointerId)
  }
  stage.onpointerup = stage.onpointercancel = e => pointers.delete(e.pointerId)
  stage.onpointerleave = () => { if (hover) { hover = null; tip.hidden = true; light() } }
  stage.onclick = e => {
    if (dragged || !map || e.target.closest('.branch')) return
    const found = pick(relative(e)), now = performance.now()
    if (found?.node && last?.node === found.node && now - last.at < 350) { last = null; return recenter(found.node) }
    last = found?.node ? {node: found.node, at: now} : null
    select(found?.node ?? found?.edge ?? null)
  }
  stage.onwheel = e => { e.preventDefault(); zoom(Math.exp(-e.deltaY * .0015), relative(e)) }
  stage.onkeydown = e => {
    if (!map) return
    const step = {ArrowLeft: [80, 0], ArrowRight: [-80, 0], ArrowUp: [0, 80], ArrowDown: [0, -80]}[e.key]
    if (step) user({x: camera.x + step[0], y: camera.y + step[1], k: camera.k})
    else if (['+', '='].includes(e.key)) zoom(1.25)
    else if (e.key === '-') zoom(.8)
    else if (e.key === '0') travel(frame())
    else if (e.key.toLowerCase() === 'f') locate()
    else return
    e.preventDefault()
  }
  for (const [id, action] of [['in', () => zoom(1.3)], ['out', () => zoom(1 / 1.3)], ['fit', () => map && travel(frame())], ['locate', () => locate()]]) document.getElementById(id).onclick = action
  scale.onclick = () => travel({x: camera.x / camera.k, y: camera.y / camera.k, k: 1})
  new ResizeObserver(() => {
    if (!map || `${stage.clientWidth}x${stage.clientHeight}` === sized) return
    cancelAnimationFrame(flight)
    view.camera ? (fits(view.camera) ? settle(view.camera) : travel(frame())) : settle(frame())
  }).observe(stage)

  return {draw, light, locate, fit: () => travel(frame()), get graph() { return map }}
}
