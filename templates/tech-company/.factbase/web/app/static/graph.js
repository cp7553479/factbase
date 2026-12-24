export const edgeKey = e => JSON.stringify([e.subject, e.predicate, e.object])
export const otherEnd = (e, id) => e.subject === id ? e.object : e.subject

// Each branch owns only the triples it revealed. A shared endpoint survives until
// it is no longer reachable through an open branch from the root.
export function visible({root, branches}) {
  const ids = new Set(root ? [root] : [])
  const edges = new Map()
  for (const id of ids) {
    for (const edge of branches.get(id) || []) {
      const key = edgeKey(edge)
      if (!edges.has(key)) edges.set(key, {edge, anchor: id})
      ids.add(otherEnd(edge, id))
    }
  }
  return {ids, edges}
}

// Work in columns on wide screens, rows in portrait. Only new nodes take slots.
function geometry(width, height) {
  const vertical = width < 790
  const breadth = vertical ? Math.min(184, Math.max(138, (width - 42) / 2)) : Math.min(212, Math.max(168, (width - 370) / 3))
  // Three rows share the space left by two label lanes and the outer margins.
  const lane = 68
  const depth = vertical ? clamp((height - 24 - 2 * lane) / 3, 60, 80) : 88
  const step = vertical ? clamp((height - depth - 30) / 2, depth + lane, 224)
    : Math.max(breadth + 166, Math.min(460, (width - breadth - 74) / 2))
  const pitch = vertical ? breadth + 20 : Math.max(122, Math.min(172, (height - 112) / 4))
  return {
    vertical, breadth, depth, step, pitch,
    half: (vertical ? depth : breadth) / 2,
    span: (vertical ? breadth : depth) / 2,
    point: (u, v) => vertical ? {x: v, y: u} : {x: u, y: v},
  }
}

function place(view, graph, g) {
  const {positions, root} = view
  for (const id of positions.keys()) if (!graph.ids.has(id)) positions.delete(id)
  if (!positions.has(root)) positions.set(root, {u: 0, v: 0})
  for (const anchor of graph.ids) {
    const origin = positions.get(anchor)
    const fresh = new Map()
    for (const edge of view.branches.get(anchor) || []) {
      const id = otherEnd(edge, anchor)
      if (!positions.has(id)) fresh.set(id, edge.subject === anchor ? 1 : -1)
    }
    if (!fresh.size) continue
    const lanes = [[], []]
    const limit = Math.ceil(fresh.size / 2)
    for (const [id, direction] of fresh) {
      let side = (Math.sign(origin.u) || direction) > 0 ? 1 : 0
      if (anchor === root && lanes[side].length >= limit) side = 1 - side
      lanes[side].push(id)
    }
    lanes.forEach((lane, side) => {
      const fold = view.mode === 'types' && !g.vertical && Math.abs(origin.u) === g.step
      const u = fold ? 0 : origin.u + g.step * (side ? 1 : -1)
      const taken = Array.from(positions.values()).filter(p => p.u === u).map(p => p.v)
      const sign = Math.sign(origin.v) || (side ? -1 : 1)
      for (const [i, id] of lane.entries()) {
        let v = origin.v + (i - (lane.length - 1) / 2) * g.pitch
        if (taken.some(t => Math.abs(t - v) < g.pitch - 1)) {
          v = sign < 0 ? Math.min(...taken) - g.pitch : Math.max(...taken) + g.pitch
        }
        positions.set(id, {u, v})
        taken.push(v)
      }
    })
  }
}

function routes({positions}, {edges}, g, name) {
  const boxes = Array.from(positions.values(), p => ({...p, w: g.half, h: g.span}))
  const pairs = new Map()
  for (const item of edges.values()) {
    const {subject, object} = item.edge
    const pair = JSON.stringify([subject, object].sort())
    if (!pairs.has(pair)) pairs.set(pair, [])
    pairs.get(pair).push(item)
  }
  const xy = (u, v) => {
    const {x, y} = g.point(u, v)
    return `${x} ${y}`
  }
  for (const group of pairs.values()) {
    const a = positions.get(group[0].anchor)
    const b = positions.get(otherEnd(group[0].edge, group[0].anchor))
    const side = Math.sign(b.u - a.u) || Math.sign(a.u) || 1
    const across = a.u === b.u
    const self = a === b
    const long = Math.abs(a.u - b.u) > g.step * 1.5
    for (const [i, item] of group.entries()) {
      const label = name(item.edge)
      const width = clamp(Math.ceil(measure.measureText(label).width) + 42, 72, 144)
      const w = g.vertical ? 24 : width / 2
      const h = g.vertical ? width / 2 : 24
      const lane = (i - (group.length - 1) / 2) * (h * 2 + 8)
      const u = self ? a.u : across ? a.u + side * (g.half + w + 38)
        : long ? a.u + side * g.step / 2 : b.u - side * g.step / 2
      const ideal = self ? a.v + g.span + h + 38 : (across ? (a.v + b.v) / 2 : long ? a.v : b.v) + lane
      let v = ideal
      for (let n = 1; boxes.some(p => Math.abs(p.u - u) < p.w + w + 4 && Math.abs(p.v - v) < p.h + h + 4); n++) {
        v = ideal + Math.ceil(n / 2) * (n % 2 ? 1 : -1) * 8
      }
      boxes.push({u, v, w, h})
      const port = (p, dir) => {
        if (self) return [p.u - dir * (g.half - 14), p.v + Math.sign(v - p.v) * (g.span + 3)]
        const offset = (g.span - 10) * Math.tanh((v - p.v) / (g.pitch * .9))
        return [p.u + (across ? side : side * dir) * (g.half + 3), p.v + offset]
      }
      const forward = item.edge.subject === group[0].anchor
      const start = forward ? port(a, 1) : port(b, -1)
      const end = forward ? port(b, -1) : port(a, 1)
      const bend = ([x, y]) => self ? xy(x, v) : xy(x + Math.sign(u - x) * Math.min(60, Math.abs(u - x) * .55), y)
      const tangent = (p, sign) => across && !self ? xy(u, v + sign * Math.max(36, Math.abs(p[1] - v) * .55)) : xy(u + Math.sign(p[0] - u) * 37, v)
      const order = Math.sign(start[1] - end[1]) || 1
      const d = `M${xy(...start)} C${bend(start)} ${tangent(start, order)} ${xy(u, v)} C${tangent(end, -order)} ${bend(end)} ${xy(...end)}`
      Object.assign(item, {d, label, width, ...g.point(u, v), arrow: across && !self ? (order < 0 ? 'down' : 'up') : (end[0] > start[0] ? 'right' : 'left')})
      if (g.vertical) item.arrow = ({up: 'left', down: 'right', left: 'up', right: 'down'})[item.arrow]
    }
  }
  return boxes.map(p => ({...g.point(p.u, p.v), w: g.vertical ? p.h : p.w, h: g.vertical ? p.w : p.h}))
}

const stage = document.querySelector('#stage')
const world = document.querySelector('#world')
const nodes = document.querySelector('#nodes')
const links = document.querySelector('#links')
const labels = document.querySelector('#labels')
const measure = document.createElement('canvas').getContext('2d')
const font = getComputedStyle(labels)
measure.font = `${font.fontWeight} ${font.fontSize} ${font.fontFamily}`
const reduce = matchMedia('(prefers-reduced-motion: reduce)')
const svg = tag => document.createElementNS('http://www.w3.org/2000/svg', tag)
const at = (el, {x, y}) => { el.style.left = `${x}px`; el.style.top = `${y}px` }
const clamp = (n, min, max) => Math.max(min, Math.min(max, n))

export function canvas({nodeLabel, edgeLabel, name, select, describe}) {
  let view, graph, boxes, selected, motion
  let g = geometry(stage.clientWidth, stage.clientHeight)
  const entities = new Map()
  const relations = new Map()
  const targets = new Map()
  const center = () => ({x: stage.clientWidth / 2, y: stage.clientHeight / 2})
  const position = id => {
    const p = view.positions.get(id)
    return g.point(p.u, p.v)
  }
  function transform(camera, ease = false) {
    const from = ease && !reduce.matches && getComputedStyle(world).transform
    motion?.cancel()
    view.camera = camera
    const {x, y, k} = camera
    world.classList.toggle('overview', k < .85)
    const mid = center()
    world.style.transform = `translate(${mid.x + x}px, ${mid.y + y}px) scale(${k})`
    if (from && from !== 'none') {
      motion = world.animate([{transform: from}, {transform: world.style.transform}],
        {duration: 220, easing: 'cubic-bezier(.2,.7,.3,1)'})
    }
    document.querySelector('#scale').textContent = `${Math.round(k * 100)}%`
  }
  function fit(initial = false) {
    if (!boxes.length) return
    const minX = Math.min(...boxes.map(p => p.x - p.w))
    const maxX = Math.max(...boxes.map(p => p.x + p.w))
    const minY = Math.min(...boxes.map(p => p.y - p.h))
    const maxY = Math.max(...boxes.map(p => p.y + p.h))
    const pad = g.vertical ? 24 : 54
    const scale = Math.min(1, (stage.clientWidth - pad) / (maxX - minX), (stage.clientHeight - pad) / (maxY - minY))
    const k = initial ? Math.max(.85, scale) : scale
    transform({x: -(minX + maxX) / 2 * k, y: -(minY + maxY) / 2 * k, k}, !initial)
  }
  function reveal(anchor, fresh) {
    const points = [anchor, ...fresh].map(position)
    const {k} = view.camera
    const mid = center()
    const shift = (axis, size) => {
      const limit = Math.max(0, mid[axis] - size * k / 2 - 10)
      const values = points.map(p => p[axis] * k)
      const low = Math.min(...values)
      const high = Math.max(...values)
      const camera = view.camera[axis]
      if (high - low > limit * 2) return clamp(-(low + high) / 2, -limit - values[0], limit - values[0])
      return clamp(camera, -limit - low, limit - high)
    }
    transform({x: shift('x', g.breadth), y: shift('y', g.depth), k}, true)
  }
  function zoom(factor, from = center(), to = from) {
    const cam = view.camera
    const mid = center()
    const k = clamp(cam.k * factor, Math.min(.25, cam.k), 2.5)
    const shift = key => to[key] - mid[key] - (from[key] - mid[key] - cam[key]) * k / cam.k
    transform({x: shift('x'), y: shift('y'), k})
  }
  function locate(key = selected, force = true) {
    const p = entities.has(key) ? position(key) : graph.edges.get(key)
    if (!p) return
    const cam = view.camera
    const mid = center()
    const k = force ? Math.max(1, cam.k) : cam.k
    const shift = (axis, size) => {
      const limit = Math.max(0, mid[axis] - size * k / 2 - 16)
      return (force ? 0 : clamp(p[axis] * k + cam[axis], -limit, limit)) - p[axis] * k
    }
    transform({x: shift('x', g.breadth), y: shift('y', g.depth), k}, true)
  }
  function light(key) {
    const edge = graph.edges.get(key)?.edge
    const near = new Set([key])
    for (const [id, item] of graph.edges) {
      const {subject, object} = item.edge
      const on = edge ? id === key : subject === key || object === key
      if (on) { near.add(subject); near.add(object) }
      const pair = relations.get(id)
      for (const el of [pair.line, pair.label]) {
        el.classList.toggle('linked', on)
        el.classList.toggle('picked', id === key)
        el.classList.toggle('far', !on && !!key)
      }
    }
    for (const [id, el] of entities) {
      el.classList.toggle('linked', near.has(id) && id !== key)
      el.classList.toggle('far', !near.has(id) && !!key)
    }
  }
  function highlight(next, reveal = false) {
    view = next
    selected = view.key
    for (const [el, id] of targets) el.setAttribute('aria-pressed', id === selected)
    light(selected)
    if (reveal) locate(selected, false)
  }
  function bind(el, key) {
    el.onclick = () => select(key)
    el.onpointerenter = e => { if (e.pointerType === 'mouse' && !pointers.size) light(key) }
    el.onpointerleave = () => light(selected)
    if (el.tagName === 'BUTTON') {
      targets.set(el, key)
      el.onfocus = () => { if (el.matches(':focus-visible')) locate(key, false) }
    }
  }
  function draw(next, animate = false) {
    view = next
    if (view.layout !== g) {
      view.positions.clear()
      view.camera = null
      view.layout = g
    }
    graph = visible(view)
    if (view.root) place(view, graph, g)
    boxes = routes(view, graph, g, edgeLabel)
    world.classList.toggle('compact', g.depth < 80)
    world.style.setProperty('--node-width', `${g.breadth}px`)
    world.style.setProperty('--node-height', `${g.depth}px`)
    for (const [id, el] of entities) {
      if (!graph.ids.has(id)) { targets.delete(el); el.remove(); entities.delete(id) }
    }
    for (const [key, {line, label}] of relations) {
      if (!graph.edges.has(key)) {
        targets.delete(label)
        line.remove(); label.remove(); relations.delete(key)
      }
    }
    const names = new Map()
    for (const id of graph.ids) names.set(name(id), (names.get(name(id)) || 0) + 1)
    for (const id of graph.ids) {
      let el = entities.get(id)
      if (!el) {
        el = document.createElement('button')
        el.className = 'node'
        el.dataset.id = id
        bind(el, id)
        nodes.append(el)
        entities.set(id, el)
        if (animate && !reduce.matches) el.animate([{opacity: 0, scale: '.82'}, {opacity: 1, scale: '1'}], {duration: 260, easing: 'ease-out'})
      }
      at(el, position(id))
      nodeLabel(el, id, names)
    }
    for (const [key, item] of graph.edges) {
      let pair = relations.get(key)
      const entering = !pair && animate && !reduce.matches
      if (!pair) {
        const line = svg('g')
        const stroke = svg('path')
        const hit = svg('path')
        const tip = svg('path')
        stroke.setAttribute('class', 'stroke')
        hit.setAttribute('class', 'hit')
        tip.setAttribute('class', 'tip')
        line.append(stroke, hit, tip)
        const label = document.createElement('button')
        label.className = 'relation'
        bind(line, key); bind(label, key)
        links.append(line); labels.append(label)
        pair = {line, stroke, hit, tip, label}
        relations.set(key, pair)
      }
      const {line, stroke, hit, tip, label} = pair
      line.classList.toggle('inherit', item.edge.predicate === null)
      for (const path of [hit, stroke]) path.setAttribute('d', item.d)
      const length = stroke.getTotalLength()
      if (entering) {
        label.animate([{opacity: 0}, {opacity: 1}], {duration: 280})
        const start = item.anchor === item.edge.subject ? length : -length
        stroke.animate([{strokeDasharray: length, strokeDashoffset: start}, {strokeDasharray: length, strokeDashoffset: 0}],
          {duration: 220, easing: 'ease-out'})
      }
      const end = stroke.getPointAtLength(length)
      const prev = stroke.getPointAtLength(length - 9)
      const angle = Math.atan2(end.y - prev.y, end.x - prev.x) * 180 / Math.PI
      tip.setAttribute('d', 'M0 0 -11 -5 -9 0 -11 5Z')
      tip.setAttribute('transform', `translate(${end.x} ${end.y}) rotate(${angle})`)
      at(label, item)
      label.style.width = `${item.width}px`
      label.dataset.arrow = item.arrow
      label.title = describe(item.edge)
      label.setAttribute('aria-label', label.title)
      const text = document.createElement('span')
      text.textContent = item.label
      label.replaceChildren(text)
    }
    const count = document.querySelector('#count')
    count.replaceChildren()
    if (view.root) {
      for (const text of [`图中 ${graph.ids.size} 个${view.mode === 'types' ? '类型' : '节点'}`, `${graph.edges.size} 条关系`]) {
        const part = document.createElement('span')
        part.textContent = text
        count.append(part)
      }
    }
    if (view.camera) transform(view.camera)
    else fit(true)
    highlight(view)
  }

  const pointers = new Map()
  let dragged = false
  function interrupt() {
    if (motion?.playState !== 'running') return
    const matrix = new DOMMatrix(getComputedStyle(world).transform)
    const mid = center()
    transform({x: matrix.e - mid.x, y: matrix.f - mid.y, k: matrix.a})
  }
  function relative(e) {
    const rect = stage.getBoundingClientRect()
    return {x: e.clientX - rect.left, y: e.clientY - rect.top}
  }
  function gesture() {
    const [a, b = a] = pointers.values()
    return {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, distance: Math.hypot(a.x - b.x, a.y - b.y)}
  }
  stage.onpointerdown = e => {
    if (!view?.camera || e.button !== 0) return
    interrupt()
    if (!pointers.size) dragged = false
    pointers.set(e.pointerId, relative(e))
  }
  stage.onpointermove = e => {
    if (!pointers.has(e.pointerId)) return
    const before = gesture()
    const p = relative(e)
    if (!dragged && pointers.size === 1 && Math.hypot(p.x - before.x, p.y - before.y) < 5) return
    dragged = true
    stage.setPointerCapture(e.pointerId)
    pointers.set(e.pointerId, p)
    const after = gesture()
    zoom(before.distance ? after.distance / before.distance : 1, before, after)
  }
  stage.onpointerup = stage.onpointercancel = e => pointers.delete(e.pointerId)
  stage.onpointerleave = e => { if (!stage.hasPointerCapture(e.pointerId)) pointers.delete(e.pointerId) }
  stage.addEventListener('click', e => { if (dragged && e.detail) e.stopPropagation() }, true)
  stage.addEventListener('wheel', e => {
    e.preventDefault()
    interrupt()
    if (view?.camera) zoom(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0017)), relative(e))
  }, {passive: false})
  const tools = {
    in: () => zoom(1.2), out: () => zoom(1 / 1.2), scale: () => zoom(1 / view.camera.k),
    fit, locate: () => locate(),
  }
  for (const [id, action] of Object.entries(tools)) {
    document.getElementById(id).onclick = () => { if (view?.camera) action() }
  }
  stage.onkeydown = e => {
    if (!view?.camera || e.metaKey || e.ctrlKey || e.altKey) return
    const action = ({'+': 'in', '=': 'in', '-': 'out', '0': 'fit', f: 'locate'})[e.key]
    if (action) tools[action]()
    else if (e.key.startsWith('Arrow')) {
      const {x, y, k} = view.camera
      transform({x: x + (e.key === 'ArrowLeft' ? 50 : e.key === 'ArrowRight' ? -50 : 0),
        y: y + (e.key === 'ArrowUp' ? 50 : e.key === 'ArrowDown' ? -50 : 0), k})
    } else return
    e.preventDefault()
  }
  new ResizeObserver(() => {
    if (document.body.classList.contains('reading') && view?.camera) {
      transform(view.camera)
      return
    }
    const next = geometry(stage.clientWidth, stage.clientHeight)
    if (next.vertical !== g.vertical || next.step !== g.step || next.pitch !== g.pitch || next.breadth !== g.breadth || next.depth !== g.depth) {
      g = next
      if (view?.root) draw(view)
    } else if (view?.camera) transform(view.camera)
  }).observe(stage)
  return {draw, highlight, locate, reveal, get graph() { return graph }, get portrait() { return g.vertical },
    batch(root) { return (g.vertical ? 2 : stage.clientHeight < 565 ? 3 : 4) * (root ? 2 : 1) }}
}
