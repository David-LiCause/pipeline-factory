// The overview graphic's drawing: an isometric factory, drawn on a canvas in code. Trays move from left
// to right, and each stop adds one thing to the pipeline on its tray. FactoryGraphic.tsx puts it on the
// page. The colors are described in DESIGN.md, Overview graphic.
//
// Layout says where things are, the parts only know how to draw themselves, and momentAt says what is
// happening at a time. Time 0 tells the whole story in one picture, for readers who never play it.

type Point = [x: number, y: number, z: number]
type Flat = [x: number, y: number]
/** A solid's three visible sides: its top, its left side and its right side. */
type Tone = [top: string, left: string, right: string]
/** The space something fills, which decides what is drawn in front of what. */
type Bounds = [x0: number, y0: number, z0: number, x1: number, y1: number, z1: number]
type Thing = { bounds: Bounds; draw: () => void }
type Step = "ingest" | "transform" | "export"

// The Greenhouse palette: change it here and in DESIGN.md together.
const palette = {
  ink: "#16302b", // outlines and lettering
  // The steps, as in the rest of the app: the border, a mix of the two, then the mark from index.css
  steps: {
    ingest: ["#cfdff7", "#7fa6d6", "#2f6db5"],
    transform: ["#f2d2bf", "#d9997a", "#b5603c"],
    export: ["#dad1f3", "#aa98dc", "#7a5fc4"],
  } as Record<Step, Tone>,
  tray: ["#9fe0cb", "#4fb898", "#1f7f66"] as Tone, // and people's shirts
  // The island
  grass: "#cfe3b4",
  earth: "#2b6e59",
  shadow: "#0d211c",
  tree: ["#7dc096", "#4b966d"],
  trunk: "#5b3a4a",
  rock: ["#e6e3f2", "#b8b3d4"],
  road: "#47655f",
  curb: "#27403b",
  // The building
  base: ["#eef3e4", "#ffffff", "#b5d3bf"] as Tone,
  floor: "#f3e3c3",
  tile: "#dcc59b",
  floorShadow: "#cbb087",
  wallLeft: "#f3eedd",
  wallRight: "#fffdf6",
  wallEnd: ["#2f7a63", "#1f5c4a"],
  wallTop: "#a9d8c0",
  boardFrame: "#1f5c4a",
  board: "#f7e6bd",
  glass: "#c5e8e4",
  // Machines and people
  belt: ["#ffffff", "#c3dccb", "#8fb9a0"] as Tone,
  slat: "#c3dccb",
  metal: ["#ffffff", "#f3f7f0", "#bcd5c5"] as Tone,
  robot: ["#dff0e6", "#b5dbc6", "#7fb89b"] as Tone,
  robotEye: "#8ff5d6",
  yellow: ["#ffe7a8", "#f7cd62", "#e8b64a"] as Tone, // the truck bed and hard hats
  approved: ["#8fe0ae", "#2fae63", "#1f7f47"] as Tone,
  skin: "#f0b48f",
  trousers: "#39506b",
  paperLine: "#7a8a86",
  tire: "#24332f",
}
const { ink, steps, tray, metal, robot, yellow, approved } = palette

// ---------- Layout: where everything is. ----------

const WIDTH = 1200
const HEIGHT = 845
const UNIT = 40.5
const ORIGIN: Flat = [484, 236] // the building's back corner, on the canvas
const GROUND = -0.35 // the floor is at 0
const BELT = 0.7
const WALL = 4.3

// The building has two wings that meet at the back corner. The left one runs along y, the right one along x.
const LEFT_END = 12.35
const RIGHT_END = 12.7
const DEPTH = 4.7
const ISLAND = { back: -0.8, left: 13.3, right: 19.7, front: 6.4 }
const MAIN = [16.95, 19.05] // the road called main

const PERIOD = 7600 // ms for one loop: every tray is worked on, then moves one stop

/** The belt: up the left wing, round the corner and down the right wing. */
const START = 11.25
const CORNER = 8.25 // how far along the route the corner is
const STEP = 3.3 // from one stop to the next
const STOP = { intent: 0, ingest: 1, rules: 2, transform: 3, export: 4, approve: 5, truck: 6 }

function along(distance: number): Flat {
  return distance < CORNER ? [3, START - distance] : [3 + distance - CORNER, 3]
}
const stopAt = (stop: number) => along(stop * STEP)

/** The five steps on the main page. On small screens a label is short, bigger and at its second place. */
const LABELS: { text: string; short: string; at: Flat; shortAt: Flat }[] = [
  { text: "Human: define intent", short: "Intent", at: [118, 200], shortAt: [116, 246] },
  { text: "AI: build ingest", short: "Ingest", at: [278, 134], shortAt: [206, 152] },
  { text: "Human: define business rules", short: "Rules", at: [440, 48], shortAt: [430, 62] },
  { text: "AI: build transform and export", short: "Transform, export", at: [770, 122], shortAt: [770, 152] },
  { text: "Human: review and merge", short: "Review", at: [1040, 270], shortAt: [1060, 290] },
]

/** A spot beside a stop. `aside` runs away from the building's back corner, `out` away from the wall. */
function beside(stop: number) {
  const [x, y] = stopAt(stop)
  const left = stop * STEP < CORNER
  const at = (aside: number, out: number): Flat => (left ? [out, y + aside] : [x + aside, out])
  const bounds = (a0: number, o0: number, z0: number, a1: number, o1: number, z1: number): Bounds => [
    ...at(a0, o0), z0, ...at(a1, o1), z1,
  ]
  return {
    left,
    at,
    bounds,
    box: (a0: number, o0: number, z0: number, a1: number, o1: number, z1: number, tone: Tone, width?: number) =>
      box(...bounds(a0, o0, z0, a1, o1, z1), tone, width),
    /** An upright rectangle that faces away from the wall. */
    front(a0: number, a1: number, out: number, z0: number, z1: number, fill: string, width?: number) {
      if (left) facingRight(out, y + a0, y + a1, z0, z1, fill, width)
      else facingLeft(x + a0, x + a1, out, z0, z1, fill, width)
    },
    plane: left ? ("right" as const) : ("left" as const),
  }
}

// Set when the graphic is mounted: the page only ever has one.
let ctx: CanvasRenderingContext2D
let scale = 1
let layer: CanvasRenderingContext2D // for things that fade
/** While a truck turns, everything on it is drawn turned around this point. */
let turn: { x: number; y: number; cos: number; sin: number } | null = null
let thin = 1 // scales line widths, for things that are still growing
const isSmall = () => scale < 0.55

// ---------- Drawing. x runs down and right, y down and left, z up. ----------

const project = (x: number, y: number, z = 0): Flat => {
  if (turn) {
    const [dx, dy] = [x - turn.x, y - turn.y]
    x = turn.x + dx * turn.cos - dy * turn.sin
    y = turn.y + dx * turn.sin + dy * turn.cos
  }
  return [ORIGIN[0] + (x - y) * 0.866 * UNIT, ORIGIN[1] + (x + y) * 0.5 * UNIT - z * UNIT]
}
const clamp = (v: number) => Math.min(1, Math.max(0, v))
const mix = (a: number, b: number, t: number) => a + (b - a) * t
/** How far t is from a to b, eased at both ends. */
const span = (t: number, a: number, b: number) => {
  const s = clamp((t - a) / (b - a))
  return s * s * (3 - 2 * s)
}

function paint(fill: string | null, width = 1.2) {
  if (fill) {
    ctx.fillStyle = fill
    ctx.fill()
  }
  if (width) {
    ctx.strokeStyle = ink
    ctx.lineWidth = width * thin
    ctx.stroke()
  }
}
function trace(points: Flat[]) {
  ctx.beginPath()
  points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)))
}
function poly(points: Point[], fill: string, width?: number) {
  trace(points.map((p) => project(...p)))
  ctx.closePath()
  paint(fill, width)
}
/** A flat rectangle on the ground or floor. */
function slab(x0: number, y0: number, x1: number, y1: number, z: number, fill: string, width?: number) {
  poly([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], fill, width)
}
/** An upright rectangle facing left (along x, at y). */
function facingLeft(x0: number, x1: number, y: number, z0: number, z1: number, fill: string, width?: number) {
  poly([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], fill, width)
}
/** An upright rectangle facing right (along y, at x). */
function facingRight(x: number, y0: number, y1: number, z0: number, z1: number, fill: string, width?: number) {
  poly([[x, y0, z0], [x, y1, z0], [x, y1, z1], [x, y0, z1]], fill, width)
}
function line(points: Point[], width = 1.2, color = ink) {
  trace(points.map((p) => project(...p)))
  ctx.strokeStyle = color
  ctx.lineWidth = width * thin
  ctx.stroke()
}
function limb(points: Point[], width: number, color: string) {
  line(points, width + 2.4)
  line(points, width, color)
}
function box(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, tone: Tone, width?: number) {
  if (turn) return turnedBox(x0, y0, z0, x1, y1, z1, tone, width)
  facingLeft(x0, x1, y1, z0, z1, tone[1], width)
  facingRight(x1, y0, y1, z0, z1, tone[2], width)
  slab(x0, y0, x1, y1, z1, tone[0], width)
}
/** A box on a turning truck. Its sides come into view and change shade as it turns. */
function turnedBox(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, tone: Tone, width?: number) {
  const { cos, sin } = turn!
  const sides: [facing: Flat, from: Flat, to: Flat][] = [
    [[-sin, cos], [x0, y1], [x1, y1]],
    [[cos, sin], [x1, y1], [x1, y0]],
    [[sin, -cos], [x1, y0], [x0, y0]],
    [[-cos, -sin], [x0, y0], [x0, y1]],
  ]
  for (const [[nx, ny], from, to] of sides) {
    if (nx + ny < 0.001) continue
    poly([[...from, z0], [...to, z0], [...to, z1], [...from, z1]], blend(tone[1], tone[2], clamp((1 + nx - ny) / 2)), width)
  }
  slab(x0, y0, x1, y1, z1, tone[0], width)
}
function blend(from: string, to: string, t: number) {
  const part = (color: string, i: number) => parseInt(color.slice(i, i + 2), 16)
  return `rgb(${[1, 3, 5].map((i) => Math.round(mix(part(from, i), part(to, i), t))).join(" ")})`
}
/** Draws something see-through as one piece, so its own parts don't show through each other. */
function fade(alpha: number, draw: () => void) {
  if (alpha >= 1) return draw()
  if (alpha <= 0) return
  const page = ctx
  layer.setTransform(1, 0, 0, 1, 0, 0)
  layer.clearRect(0, 0, layer.canvas.width, layer.canvas.height)
  layer.setTransform(page.getTransform())
  layer.lineJoin = layer.lineCap = "round"
  ctx = layer
  draw()
  ctx = page
  ctx.save()
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.globalAlpha = alpha
  ctx.drawImage(layer.canvas, 0, 0)
  ctx.restore()
}
function circle([x, y]: Flat, r: number, fill: string, width?: number) {
  ctx.beginPath()
  ctx.arc(x, y, r, 0, 7)
  paint(fill, width)
}
function rounded(x: number, y: number, w: number, h: number, r: number, fill: string, width?: number) {
  ctx.beginPath()
  ctx.roundRect(x, y, w, h, r)
  paint(fill, width)
}
function cylinder(x: number, y: number, z0: number, z1: number, r: number, [top, left, right]: Tone) {
  const [cx, base] = project(x, y, z0)
  const [, lid] = project(x, y, z1)
  const rx = r * 1.2247 * UNIT
  const ry = r * 0.7071 * UNIT
  const side = (from: number) => {
    ctx.beginPath()
    ctx.moveTo(from, lid)
    ctx.lineTo(from, base)
    ctx.ellipse(cx, base, rx, ry, 0, from < cx ? Math.PI : Math.acos((from - cx) / rx), 0, true)
    ctx.lineTo(cx + rx, lid)
  }
  side(cx - rx)
  paint(left)
  side(cx + rx * 0.1)
  paint(right, 0)
  side(cx - rx)
  paint(null)
  ctx.beginPath()
  ctx.ellipse(cx, lid, rx, ry, 0, 0, 7)
  paint(top)
}
/** The directions, in x, y and z, that a surface's lettering reads and runs down. */
const planes = {
  left: [[1, 0, 0], [0, 0, -1]],
  right: [[0, -1, 0], [0, 0, -1]],
  across: [[0, -1, 0], [1, 0, 0]], // on the floor, reading up and to the right
} as const
const font = (size: number) => `600 ${size}px Inter, system-ui, sans-serif`
/** Draws flat on a surface, around a point. */
function drawOn(plane: keyof typeof planes, at: Point, draw: () => void) {
  const [cx, cy] = project(...at)
  const [[a, b], [c, d]] = planes[plane].map(([x, y, z]) => {
    const [px, py] = project(at[0] + x, at[1] + y, at[2] + z)
    return [(px - cx) / UNIT, (py - cy) / UNIT]
  })
  ctx.save()
  ctx.transform(a, b, c, d, cx, cy)
  draw()
  ctx.restore()
}
/** Lettering that lies on a surface. */
function textOn(plane: keyof typeof planes, text: string, at: Point, size: number, color = ink) {
  drawOn(plane, at, () => {
    ctx.font = font(size)
    ctx.textAlign = "center"
    ctx.textBaseline = "middle"
    ctx.fillStyle = color
    ctx.fillText(text, 0, 0)
  })
}
/** Draws something at part of its size, with its lines as thin to match. */
function growing(size: number, draw: () => void) {
  thin = size
  draw()
  thin = 1
}
/** Open strokes around the current point, such as an icon. */
function strokes(lines: Flat[][], width: number, color = ink) {
  for (const points of lines) {
    trace(points)
    ctx.strokeStyle = color
    ctx.lineWidth = width * thin
    ctx.stroke()
  }
}

// ---------- The still parts, drawn once and kept as an image. ----------

/** The island follows the building: two wings, with rounded corners. */
function islandEdge(z: number): Point[] {
  const { back, left, right, front } = ISLAND
  const corners: Flat[] = [[back, back], [right, back], [right, front], [front, front], [front, left], [back, left]]
  return corners.flatMap(([x, y], i) => {
    const towards = ([a, b]: Flat): Flat => [Math.sign(a - x) * 1.2, Math.sign(b - y) * 1.2]
    const before = towards(corners[(i + 5) % 6])
    const after = towards(corners[(i + 1) % 6])
    return Array.from({ length: 11 }, (_, step): Point => {
      const angle = (step / 20) * Math.PI
      const [p, q] = [1 - Math.sin(angle), 1 - Math.cos(angle)]
      return [x + before[0] * p + after[0] * q, y + before[1] * p + after[1] * q, z]
    })
  })
}
function island(z: number, fill: string, width: number) {
  poly(islandEdge(z), fill, width)
}
function tree(x: number, y: number, height: number) {
  const [cx, cy] = project(x, y, GROUND)
  const w = height * 0.2 * UNIT
  const top = cy - height * UNIT
  const shade = height * 0.4
  poly([[x, y, GROUND], [x - shade, y + 0.1, GROUND], [x - shade * 0.85, y - 0.35, GROUND]], palette.shadow, 0)
  rounded(cx - 3, cy - 16, 6, 16, 0, palette.trunk)
  ctx.beginPath()
  ctx.moveTo(cx - w, cy - 14)
  ctx.lineTo(cx, top)
  ctx.lineTo(cx + w, cy - 14)
  ctx.quadraticCurveTo(cx, cy - 4, cx - w, cy - 14)
  paint(palette.tree[0])
  ctx.beginPath()
  ctx.moveTo(cx + w * 0.25, cy - 9)
  ctx.lineTo(cx, top)
  ctx.lineTo(cx + w, cy - 14)
  ctx.quadraticCurveTo(cx + w * 0.7, cy - 10, cx + w * 0.25, cy - 9)
  paint(palette.tree[1], 0)
  for (const [dx, dy] of [[-0.3, 0.35], [0.2, 0.5], [-0.1, 0.62]]) {
    const [bx, by] = [cx + dx * w, cy - dy * height * UNIT]
    trace([[bx - 4, by], [bx - 1, by + 5], [bx + 3, by]])
    paint(null, 1)
  }
}
function rock(x: number, y: number, size: number) {
  const [cx, cy] = project(x, y, GROUND)
  const shape = (points: Flat[], fill: string) => {
    trace(points.map(([a, b]): Flat => [cx + a * size, cy + b * size]))
    ctx.closePath()
    paint(fill)
  }
  shape([[-14, 0], [-10, -12], [1, -17], [12, -9], [15, 1], [3, 6]], palette.rock[0])
  shape([[1, -17], [12, -9], [15, 1], [3, 6], [4, -7]], palette.rock[1])
}
function tuft(x: number, y: number) {
  const [cx, cy] = project(x, y, GROUND)
  for (const d of [-4, 0, 4]) {
    trace([[cx + d * 0.4, cy], [cx + d, cy - 7 + Math.abs(d) * 0.4]])
    paint(null, 1.1)
  }
}

function road() {
  const { back, front } = ISLAND
  const [from, to] = MAIN
  ctx.save()
  trace(islandEdge(GROUND).map((p) => project(...p)))
  ctx.clip()
  // A short road joins main, as a branch does.
  slab(RIGHT_END, 1.75, from + 0.1, 4.3, GROUND, palette.road)
  slab(from, back, to, front, GROUND, palette.road)
  slab(from - 0.2, 1.8, from + 0.3, 4.25, GROUND, palette.road, 0)
  slab(from, back, from + 0.22, 1.75, GROUND, palette.curb, 0)
  slab(from, 4.3, from + 0.22, front, GROUND, palette.curb, 0)
  const middle = (from + to) / 2
  for (const y of [-0.5, 0.9, 5.4]) slab(middle - 0.07, y, middle + 0.07, y + 0.75, GROUND, "#fff", 0)
  textOn("across", "main", [middle + 0.05, 3.5, GROUND], 42, "#fff")
  ctx.restore()
}

function building() {
  // The base and floor
  const [b0, b1] = [-0.3, DEPTH + 0.25]
  const [l, r] = [LEFT_END + 0.25, RIGHT_END + 0.25]
  facingRight(b1, b1, l, GROUND, 0, palette.base[2], 1.4)
  facingLeft(b1, r, b1, GROUND, 0, palette.base[1], 1.4)
  facingLeft(b0, b1, l, GROUND, 0, palette.base[1], 1.4)
  facingRight(r, b0, b1, GROUND, 0, palette.base[2], 1.4)
  poly([[b0, b0, 0], [r, b0, 0], [r, b1, 0], [b1, b1, 0], [b1, l, 0], [b0, l, 0]], palette.base[0], 1.4)
  poly(
    [[0, 0, 0], [RIGHT_END, 0, 0], [RIGHT_END, DEPTH, 0], [DEPTH, DEPTH, 0], [DEPTH, LEFT_END, 0], [0, LEFT_END, 0]],
    palette.floor,
  )
  for (let i = 1; i < 13; i++) {
    const far = i < DEPTH
    line([[i, 0, 0], [i, far ? LEFT_END : DEPTH, 0]], 0.7, palette.tile)
    if (i < LEFT_END) line([[0, i, 0], [far ? RIGHT_END : DEPTH, i, 0]], 0.7, palette.tile)
  }
  // The walls
  facingRight(0, 0, LEFT_END, 0, WALL, palette.wallLeft)
  facingLeft(0, RIGHT_END, 0, 0, WALL, palette.wallRight)
  facingLeft(b0, 0, l, 0, WALL, palette.wallEnd[0])
  facingRight(0, LEFT_END, l, 0, WALL, palette.wallEnd[1])
  facingRight(r, b0, 0, 0, WALL, palette.wallEnd[1])
  facingLeft(RIGHT_END, r, 0, 0, WALL, palette.wallEnd[0])
  poly([[b0, b0, WALL], [r, b0, WALL], [r, 0, WALL], [0, 0, WALL], [0, l, WALL], [b0, l, WALL]], palette.wallTop, 1.4)
}

/** A framed board on the left wing's wall. y runs from right to left. */
function board(y0: number, y1: number, draw: () => void) {
  facingRight(0, y0, y1, 1.35, 3.7, palette.boardFrame)
  facingRight(0, y0 + 0.15, y1 - 0.15, 1.5, 3.55, palette.board)
  drawOn("right", [0, (y0 + y1) / 2, 2.52], draw)
}

function drawStill() {
  // The island, built up in thin layers: its shadow, its side, then the grass.
  for (let d = 1.75; d > 1.35; d -= 0.02) island(GROUND - d, palette.shadow, 0)
  island(GROUND - 1.35, palette.earth, 1.4)
  for (let d = 1.33; d > 0; d -= 0.02) island(GROUND - d, palette.earth, 0)
  island(GROUND, palette.grass, 1.4)
  road()
  tree(14.6, 0.3, 3.5)
  tree(15.9, 0.9, 2.5)
  building()

  // What the pipeline is for: a target
  board(9.55, 11.95, () => {
    for (const [r, fill] of [[34, "#fff"], [23, yellow[1]], [12, "#fff"]] as const) circle([0, 0], r, fill, 1.6)
    circle([0, 0], 4, ink, 0)
    strokes([[[0, 0], [30, -30]], [[30, -30], [30, -38]], [[30, -30], [38, -30]]], 3)
  })
  // The business rules: a checklist
  board(1.1, 4.5, () => {
    for (const y of [-26, 0, 26]) {
      rounded(-50, y - 8, 16, 16, 3, "#fff", 1.6)
      strokes([[[-46, y], [-43, y + 4], [-37, y - 5]]], 2.6, approved[2])
      strokes([[[-22, y], [y ? 46 : 30, y]]], 4, palette.paperLine)
    }
  })

  for (const step of Object.keys(steps) as Step[]) sign(step)
  // The window
  facingLeft(9.9, 11.9, 0, 1.6, 3.4, palette.glass)
  poly([[10.3, 0, 1.6], [10.8, 0, 1.6], [11.6, 0, 3.4], [11.1, 0, 3.4]], "rgb(255 255 255 / 0.55)", 0)
  line([[10.9, 0, 1.6], [10.9, 0, 3.4]])
  line([[9.9, 0, 2.5], [11.9, 0, 2.5]])

  // Shadows under the belt
  slab(2.3, 2.3, 4.15, 12.1, 0, palette.floorShadow, 0)
  slab(4.15, 2.3, RIGHT_END, 4.15, 0, palette.floorShadow, 0)

  tree(5.75, 5.75, 1.5)
  rock(5.6, 9.4, 0.9)
  rock(9.3, 5.8, 1)
  rock(19.3, 1.6, 0.7)
  for (const [x, y] of [[5.7, 7.6], [5.5, 11.6], [7.4, 5.7], [11.4, 5.9], [14.2, 5.5], [15.8, 5.2], [2, 13], [19.4, 4.6]]) tuft(x, y)
}

// ---------- The parts. Each draws itself where it is told to. ----------

/** The step's icon and name on the wall, in its color. Too small to read on phones, so left out there. */
function sign(step: Step) {
  if (isSmall()) return
  const { at, front, plane } = beside(STOP[step])
  front(-1.75, 1.35, 0, 3.15, 3.9, steps[step][0])
  drawOn(plane, [...at(-0.2, 0), 3.51], () => {
    const name = step[0].toUpperCase() + step.slice(1)
    ctx.font = font(17)
    ctx.textBaseline = "middle"
    ctx.fillStyle = ink
    const start = -(ctx.measureText(name).width + 22) / 2
    ctx.fillText(name, start + 22, 0)
    ctx.translate(start + 7, 0)
    strokes(ICON[step].map((points) => points.map(([x, y]): Flat => [x * 0.55, y * 0.55])), 2)
  })
}

const SLAT = STEP / 5 // between slats: a whole number of them fit in a step, so the loop has no jump
function belts(travelled: number): Thing[] {
  const legs: [area: [number, number, number, number], feet: Flat[], from: number, to: number][] = [
    [[2.15, 2.15, 3.85, 3.85], [[3.7, 3.7]], 0, 0],
    [[2.15, 3.85, 3.85, 12.1], [[3.7, 6], [3.7, 9], [3.7, 11.9], [2.3, 11.9]], -0.85, CORNER - 0.86],
    [[3.85, 2.15, 13.4, 3.85], [[6, 3.7], [9, 3.7], [12.5, 3.7]], CORNER + 0.86, 18.6],
  ]
  return legs.map(([[x0, y0, x1, y1], feet, from, to]) => ({
    bounds: [x0, y0, 0, x1, y1, BELT],
    draw() {
      for (const [x, y] of feet) box(x - 0.08, y - 0.08, 0, x + 0.08, y + 0.08, 0.45, metal, 1)
      box(x0, y0, 0.4, x1, y1, BELT, palette.belt, 1.4)
      // Slats that travel with the trays
      for (let d = (travelled % SLAT) - 2 * SLAT; d < to; d += SLAT) {
        if (d < from) continue
        const [x, y] = along(d)
        const [dx, dy] = d < CORNER ? [0.72, 0] : [0, 0.72]
        line([[x - dx, y - dy, BELT], [x + dx, y + dy, BELT]], 0.9, palette.slat)
      }
    },
  }))
}

// What each step adds to a tray. They sit at three of its corners, with the README at the front.
const SPOT: Record<Step, Flat> = { ingest: [-0.4, 0.36], transform: [-0.4, -0.4], export: [0.36, -0.4] }

/** What a step makes: raw data as a stack of discs, models as a cube and an export as a parcel. */
function product(step: Step, x: number, y: number, z: number, size = 1) {
  const r = 0.24 * size
  const tone = steps[step]
  if (step === "ingest") {
    cylinder(x, y, z, z + r, r, tone)
    cylinder(x, y, z + r, z + 2 * r, r, tone)
    return
  }
  box(x - r, y - r, z, x + r, y + r, z + 2 * r, tone, 1.1)
  if (step === "export") {
    slab(x - r / 4, y - r, x + r / 4, y + r, z + 2 * r, "#fff", 0.9)
    facingLeft(x - r / 4, x + r / 4, y + r, z + r * 1.08, z + 2 * r, "#fff", 0.9)
  }
}

/**
 * A tray after some of its stops: 1 is the README, 2 ingest, 3 the rules, 4 transform, 5 export, 6 approved.
 * Part of the way through a stop, its line or check mark is still growing. `adding` is what an arm is
 * lowering onto the tray.
 */
type Tray = { at: Flat; z: number; alpha: number; done: number; adding?: { step: Step; z: number } }
function drawTray({ at: [x, y], z, done, adding }: Tray) {
  const top = z + 0.14
  const progress = (stop: number) => clamp(done - stop)
  box(x - 0.75, y - 0.75, z, x + 0.75, y + 0.75, top, tray)
  if (progress(STOP.intent)) sheet(sheetOn([x, y], top), progress(STOP.rules) > 0, 1)
  const spot = (step: Step): Point => [x + SPOT[step][0], y + SPOT[step][1], top]
  for (const [from, to] of [["ingest", "transform"], ["transform", "export"]] as const) {
    const [a, b] = [spot(from), spot(to)]
    const grown = progress(STOP[to])
    if (grown) line([a, [mix(a[0], b[0], grown), mix(a[1], b[1], grown), top]], 3)
  }
  const depth = (step: Step) => project(...spot(step))[1]
  for (const step of (["transform", "ingest", "export"] as Step[]).sort((a, b) => depth(a) - depth(b))) {
    const [sx, sy] = spot(step)
    if (progress(STOP[step])) product(step, sx, sy, top)
    else if (adding?.step === step) product(step, sx, sy, adding.z)
  }
  const approval = progress(STOP.approve)
  if (approval) check(...project(x, y, top + 1.2), 13 * approval)
}
function check(x: number, y: number, size: number) {
  circle([x, y], size, approved[1], 1.4)
  const s = size / 11
  strokes([[[x - 5 * s, y], [x - 1.5 * s, y + 4 * s], [x + 5.5 * s, y - 4 * s]]], 2.6 * s, "#fff")
}
function trayThing(tray: Tray): Thing {
  const { at: [x, y], z, alpha } = tray
  return {
    bounds: [x - 0.75, y - 0.75, z, x + 0.75, y + 0.75, z + 0.6],
    draw: () => fade(alpha, () => drawTray(tray)),
  }
}

/** Where the README lies on a tray: its four corners, clockwise from the back. */
function sheetOn([x, y]: Flat, z: number): Flat[] {
  const [near, far] = [-0.02, 0.68]
  return [project(x + near, y + near, z), project(x + far, y + near, z), project(x + far, y + far, z), project(x + near, y + far, z)]
}
/** The README. `flat` is 0 when it is held up and 1 when it lies on a tray. Rules show as ticks. */
function sheet(corners: Flat[], rules: boolean, flat: number) {
  const at = (u: number, v: number): Flat => {
    const [a, b, c, d] = corners
    const side = (i: 0 | 1) => mix(mix(a[i], b[i], u), mix(d[i], c[i], u), v)
    return [side(0), side(1)]
  }
  const start = at(0.5, 0)
  ctx.beginPath()
  ctx.moveTo(...start)
  for (const i of [1, 2, 3, 0]) ctx.arcTo(...corners[i], ...corners[(i + 1) % 4], 3 * (1 - flat))
  ctx.closePath()
  paint("#fff", mix(1.3, 1.1, flat))
  for (const row of [-1, 0, 1]) {
    const v = 0.5 + row * mix(0.237, 0.271, flat)
    const from = rules ? mix(0.433, 0.4, flat) : mix(0.2, 0.171, flat)
    strokes([[at(from, v), at(mix(0.8, 0.829, flat), v)]], mix(2, 1.5, flat), palette.paperLine)
    if (!rules) continue
    const tick = [
      at(mix(0.167, 0.143, flat), v),
      at(mix(0.233, 0.2, flat), v + 0.053 * (1 - flat)),
      at(mix(0.333, 0.257, flat), v - 0.079 * (1 - flat)),
    ]
    strokes([tick], mix(2, 3.4, flat), approved[1])
  }
}

/** A person beside the belt. Their other arm is a part of its own, because it reaches over the tray. */
function person(stop: number): Thing {
  const { at, bounds, left } = beside(stop)
  const [x, y] = at(0, 1.5)
  const side = left ? 1 : -1 // the side of the body the other arm is on
  return {
    bounds: bounds(-0.4, 1.1, 0, 0.4, 1.9, 2.1),
    draw() {
      const [cx, cy] = project(x, y)
      ctx.beginPath()
      ctx.ellipse(cx - 5, cy, 17, 7, 0, 0, 7)
      paint(palette.floorShadow, 0)
      for (const d of [-5, 5]) rounded(cx + d - 4.5, cy - 27, 9, 29, 3, palette.trousers)
      const arm = (out: number, z: number): Point => [x + out * side, y - out * side, z]
      limb([arm(-0.3, 1.3), arm(-0.42, 0.85)], 6, tray[1])
      rounded(cx - 12, cy - 55, 24, 33, 8, tray[1])
      circle([cx, cy - 66], 11, palette.skin)
      ctx.beginPath()
      ctx.arc(cx, cy - 68, 11.5, Math.PI, 0)
      ctx.closePath()
      paint(yellow[1])
      rounded(cx - 15, cy - 70, 30, 4, 2, yellow[1])
      for (const d of [-4, 4]) circle([cx + d, cy - 62], 1.4, ink, 0)
    },
  }
}

/** A hand, and what it holds. `size` grows a new page, and `landed` is how flat it lies on the tray. */
type Hand = { at: Point; size: number; landed: number }

/** A person's arm that reaches over the tray, holding a page or the stamp. */
function reaching(stop: number, hand: Hand): Thing {
  const { at, bounds, left } = beside(stop)
  const [x, y] = at(0, 1.5)
  const side = left ? 1 : -1
  const [hx, hy, hz] = hand.at
  const over = (left ? hx : hy) > 2.2 // over the tray, or still behind the belt
  return {
    bounds: over ? bounds(-0.5, 1.95, 1.31, 0.7, 3.6, 2.6) : bounds(-0.5, 1.91, 0, 0.5, 2.2, 2.1),
    draw() {
      const shoulder: Point = [x + 0.26 * side, y - 0.26 * side, 1.35]
      const elbow: Point = [mix(shoulder[0], hx, 0.5), mix(shoulder[1], hy, 0.5), Math.min(1.2, hz)]
      limb([shoulder, elbow, hand.at], 6, tray[1])
      const [cx, cy] = project(...hand.at)
      if (stop === STOP.approve) {
        circle([cx, cy], 4.5, palette.skin)
        box(hx - 0.2, hy - 0.2, hz - 0.34, hx + 0.2, hy + 0.2, hz - 0.12, approved, 1.1)
        return
      }
      if (hand.size) {
        const held = [[-15, -19], [15, -19], [15, 19], [-15, 19]].map(([a, b]): Flat => [
          cx + hand.size * (8 + a * 0.9928 - b * 0.1197),
          cy + hand.size * (-10 + a * 0.1197 + b * 0.9928),
        ])
        const lying = sheetOn(stopAt(stop), BELT + 0.14)
        const corners = held.map(([a, b], i): Flat => [mix(a, lying[i][0], hand.landed), mix(b, lying[i][1], hand.landed)])
        growing(hand.size, () => sheet(corners, stop === STOP.rules, hand.landed))
      }
      circle([cx - 4 * hand.size, cy + 3 * hand.size], 4.5, palette.skin)
    },
  }
}

// The icon on each sign, as in ui.tsx: in, mixed and out.
const ICON: Record<Step, Flat[][]> = {
  ingest: [[[0, -13], [0, 5]], [[-7, -2], [0, 5], [7, -2]], [[-12, 6], [-12, 13], [12, 13], [12, 6]]],
  transform: [
    [[-13, 8], [-6, 8], [6, -8], [13, -8]], [[-13, -8], [-6, -8], [6, 8], [13, 8]],
    [[8, -13], [13, -8], [8, -3]], [[8, 13], [13, 8], [8, 3]],
  ],
  export: [[[0, 6], [0, -12]], [[-7, -5], [0, -12], [7, -5]], [[-12, 6], [-12, 13], [12, 13], [12, 6]]],
}

/** The machine a robot takes its step's product from. After one is taken, the others move up as a new one comes. */
function machine(step: Step, { taken, refilled }: Arm): Thing {
  const { at, bounds, box, front } = beside(STOP[step])
  const tone = steps[step]
  return {
    bounds: bounds(-1.3, 0.1, 0, 0.9, 1, 3),
    draw() {
      box(-1.3, 0.1, 0, 0.9, 1, 2.15, tone, 1.4)
      front(-1.05, 0.65, 1, 0.7, 1.85, tone[0])
      for (const z of [0.98, 1.27, 1.56]) line([[...at(-0.9, 1), z], [...at(0.5, 1), z]], 2, tone[2])
      const items = taken ? [-1, 0, 1] : [0, 1, 2]
      for (const i of items) {
        const size = i < 0 ? refilled : 1
        if (size) growing(size, () => product(step, ...at(-0.75 + (i + (taken ? refilled : 0)) * 0.55, 0.55), 2.15, size))
      }
    },
  }
}

const HELD = 0.64 // from the end of an arm down to the bottom of what it holds
/** A robot's arm. It takes a product from the machine and holds it until it is over the next tray. */
type Arm = { hand: Point; holding: boolean; taken: boolean; refilled: number; blink: number }
function robotThings(step: Step, { hand, holding, blink }: Arm): Thing[] {
  const { at, bounds, box: boxBeside, front } = beside(STOP[step])
  return [
    {
      bounds: bounds(0.8, 1.1, 0, 1.7, 1.9, 1.3),
      draw() {
        boxBeside(0.8, 1.1, 0, 1.7, 1.9, 1.3, robot)
        front(0.91, 1.59, 1.9, 0.68, 1.16, ink)
        const eye = 0.09 * (1 - blink)
        for (const aside of [1.1, 1.4]) line([[...at(aside, 1.9), 0.92 - eye], [...at(aside, 1.9), 0.92 + eye]], 3.4, palette.robotEye)
      },
    },
    {
      bounds: bounds(-0.8, 1.05, 1.31, 1.7, 3.7, 3.6),
      draw() {
        // Two equal links, with the elbow bent upwards.
        const shoulder: Point = [...at(1.25, 1.5), 1.35]
        const [dx, dy, dz] = [hand[0] - shoulder[0], hand[1] - shoulder[1], hand[2] - shoulder[2]]
        const reach = Math.hypot(dx, dy, dz)
        const up: Point = [-dz * dx, -dz * dy, reach * reach - dz * dz]
        const bend = Math.sqrt(Math.max(0, 1.5 ** 2 - reach ** 2 / 4)) / (Math.hypot(...up) || 1)
        const elbow: Point = [
          shoulder[0] + dx / 2 + up[0] * bend,
          shoulder[1] + dy / 2 + up[1] * bend,
          shoulder[2] + dz / 2 + up[2] * bend,
        ]
        const [hx, hy, hz] = hand
        if (holding) product(step, hx, hy, hz - HELD)
        box(hx - 0.2, hy - 0.2, hz - 0.16, hx + 0.2, hy + 0.2, hz - 0.06, metal, 1.1)
        limb([shoulder, elbow], 11, robot[1])
        limb([elbow, hand], 8, robot[0])
        circle(project(...shoulder), 8, yellow[1])
        circle(project(...elbow), 7, yellow[1])
        circle(project(...hand), 5, yellow[1])
      },
    },
  ]
}

/** Where a truck is: its bed's middle, and its heading as a turn from the way it faces at the dock. */
type Truck = { at: Flat; heading: number; alpha: number; cargo: boolean }

/** A truck `driven` this far from the dock: straight on, then round the corner and up main. */
function onRoad(driven: number): { at: Flat; heading: number } {
  const [x, y] = stopAt(STOP.truck)
  const [straight, radius] = [2.05, 1.2]
  if (driven < straight) return { at: [x + driven, y], heading: 0 }
  const angle = Math.min((driven - straight) / radius, Math.PI / 2)
  const beyond = Math.max(0, driven - ROAD_TURN)
  return {
    at: [x + straight + Math.sin(angle) * radius, y - (1 - Math.cos(angle)) * radius - beyond],
    heading: -angle,
  }
}
const ROAD_TURN = 2.05 + (1.2 * Math.PI) / 2 // how far a truck drives to be on main

function truck({ at: [x, y], heading, alpha, cargo }: Truck): Thing[] {
  const wheel = (wx: number) =>
    drawOn("left", [wx, y + 0.86, GROUND + 0.32], () => {
      circle([0, 0], 12, palette.tire)
      circle([0, 0], 5, "#fff")
    })
  const shade = () => slab(x - 1.1, y - 0.8, x + 2.2, y + 1.05, GROUND, palette.curb, 0)
  const bed = () => {
    box(x - 1, y - 0.86, 0.3, x + 1, y + 0.86, BELT, yellow)
    wheel(x - 0.5)
  }
  const cab = () => {
    box(x + 1.02, y - 0.86, 0.05, x + 2.2, y + 0.86, 1.65, metal)
    facingLeft(x + 1.3, x + 2, y + 0.86, 0.85, 1.42, palette.glass)
    if (Math.cos(heading) + Math.sin(heading) > 0.001)
      facingRight(x + 2.2, y - 0.68, y + 0.68, 0.85, 1.42, palette.glass)
    wheel(x + 1.62)
  }
  const load: Tray = { at: [x, y], z: BELT, alpha: 1, done: 6 }
  if (!heading) {
    // At the dock its parts are separate, so that a tray can slide on between them.
    const parts: Thing[] = [
      { bounds: [x - 1, y - 0.86, GROUND, x + 1, y + 0.86, BELT], draw: () => (shade(), bed()) },
      { bounds: [x + 1.02, y - 0.86, GROUND, x + 2.2, y + 0.86, 1.65], draw: cab },
    ]
    return cargo ? [...parts, trayThing(load)] : parts
  }
  const [cos, sin] = [Math.cos(heading), Math.sin(heading)]
  const corners = [[-1, -0.86], [-1, 0.86], [2.2, -0.86], [2.2, 0.86]].map(([a, b]) => [x + a * cos - b * sin, y + a * sin + b * cos])
  const [xs, ys] = [corners.map(([a]) => a), corners.map(([, b]) => b)]
  const draw = () => {
    turn = { x, y, cos, sin }
    shade()
    const back = () => {
      bed()
      if (cargo) drawTray(load)
    }
    for (const part of cos + sin > 0 ? [back, cab] : [cab, back]) part()
    turn = null
  }
  return [{ bounds: [Math.min(...xs), Math.min(...ys), GROUND, Math.max(...xs), Math.max(...ys), 1.65], draw: () => fade(alpha, draw) }]
}

// ---------- Depth: draw whatever is behind something before it. ----------

/** Whether a is behind b: below it, or further back on either axis. */
function isBehind(a: Bounds, b: Bounds) {
  const gap = 0.02
  if (a[5] <= b[2] + gap) return true
  const further = a[3] <= b[0] + gap || a[4] <= b[1] + gap
  return further && !(b[5] <= a[2] + gap || b[3] <= a[0] + gap || b[4] <= a[1] + gap)
}
function drawInOrder(things: Thing[]) {
  const areas = things.map(({ bounds: [x0, y0, z0, x1, y1, z1] }) => ({
    left: project(x0, y1)[0],
    right: project(x1, y0)[0],
    top: project(x0, y0, z1)[1],
    bottom: project(x1, y1, z0)[1],
  }))
  const drawn = new Set<number>()
  const visit = (i: number) => {
    if (drawn.has(i)) return
    drawn.add(i)
    const a = areas[i]
    areas.forEach((b, j) => {
      const overlap = a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom
      if (!drawn.has(j) && overlap && isBehind(things[j].bounds, things[i].bounds)) visit(j)
    })
    things[i].draw()
  }
  things.forEach((_, i) => visit(i))
}

// ---------- One moment: what is happening, apart from where things are and how they look. ----------

type Moment = {
  travelled: number // how far the belt has moved
  trays: Tray[]
  hands: { intent: Hand; rules: Hand; approve: Hand }
  arms: Record<Step, Arm>
  trucks: Truck[]
}

/** In front of the person or robot at a stop. */
function reach(stop: number, aside: number, out: number, z: number): Point {
  return [...beside(stop).at(aside, out), z]
}
type Keyframe = [time: number, at: Point]
function keyframed(t: number, frames: Keyframe[]): Point {
  let i = 0
  while (i < frames.length - 2 && t > frames[i + 1][0]) i++
  const [[from, a], [to, b]] = [frames[i], frames[i + 1]]
  const s = span(t, from, to)
  return [mix(a[0], b[0], s), mix(a[1], b[1], s), mix(a[2], b[2], s)]
}

// The loop, as shares of it from 0 to 1. First everyone adds their part, then the trays move.
const PLACED = 0.13 // parts and pages are on their trays
const MOVE = [0.48, 0.84] // the belt runs
const TAKEN = 0.52 // the arms take their next part
const STAMPED = 0.92

/** Brings a page down onto the tray, then takes a new one. */
function writing(stop: number, t: number): Hand {
  const ready = reach(stop, -0.1, 2.3, 1.75)
  const down = reach(stop, 0, 2.95, 0.95)
  const side = reach(stop, -0.3, 1.9, 0.95)
  return {
    at: keyframed(t, [[0, ready], [0.02, ready], [PLACED, down], [0.15, down], [0.23, ready], [0.32, side], [0.8, side], [0.97, ready], [1, ready]]),
    size: t < PLACED ? 1 : span(t, 0.82, 0.95),
    landed: t < PLACED ? span(t, 0.03, PLACED) : 0,
  }
}
/** Stamps the README of the tray that has just arrived. */
function stamping(t: number): Hand {
  const ready = reach(STOP.approve, 0.4, 2.2, 1.95)
  const side = reach(STOP.approve, 0.35, 1.95, 1.15)
  const above = reach(STOP.approve, 0.33, 3.2, 1.75)
  const down = reach(STOP.approve, 0.33, 3.33, BELT + 0.14 + 0.34)
  return {
    at: keyframed(t, [[0, ready], [0.05, ready], [0.2, side], [0.72, side], [0.8, ready], [0.87, above], [0.91, down], [0.93, down], [1, ready]]),
    size: 1,
    landed: 0,
  }
}
/** Lowers a part onto the tray, then takes the next one from the machine while the belt runs. */
function lifting(step: Step, t: number): Arm {
  const stop = STOP[step]
  const [x, y] = stopAt(stop)
  const over = (z: number): Point => [x + SPOT[step][0], y + SPOT[step][1], z]
  const stock = (z: number) => reach(stop, 0.35, 0.55, z)
  const [ready, down] = [2.3, BELT + 0.14 + HELD]
  return {
    hand: keyframed(t, [
      [0, over(ready)], [0.02, over(ready)], [PLACED, over(down)], [0.15, over(down)], [0.23, over(ready)],
      [0.27, over(ready)], [0.43, stock(3.2)], [0.51, stock(2.15 + HELD)], [0.53, stock(2.15 + HELD)],
      [0.6, stock(3.2)], [0.84, over(ready)], [1, over(ready)],
    ]),
    holding: t >= TAKEN,
    taken: t >= TAKEN,
    refilled: span(t, 0.62, 0.76),
    blink: span(t, 0.3, 0.315) - span(t, 0.325, 0.34),
  }
}
/** One truck leaves with a finished tray. The next comes up main and backs into the dock. */
function trucks(t: number): Truck[] {
  const all: Truck[] = []
  const gone = clamp((t - 0.02) / 0.27)
  if (gone < 1) {
    const driven = 5.3 * gone ** 1.7
    all.push({ ...onRoad(driven), alpha: 1 - span(driven, 3.2, 5.2), cargo: true })
  }
  if (t > 0.26) {
    const start = 5
    const up = clamp((t - 0.26) / 0.19)
    const back = span(t, 0.455, 0.65)
    if (back) all.push({ ...onRoad(ROAD_TURN * (1 - back)), alpha: 1, cargo: false })
    else {
      const left = start * (1 - up) ** 1.7 // still to go to the corner
      const { at: [x, y], heading } = onRoad(ROAD_TURN)
      all.push({ at: [x, y + left], heading, alpha: span(t, 0.26, 0.33), cargo: false })
    }
  }
  return all
}

function momentAt(time: number): Moment {
  const t = (time / PERIOD) % 1
  const move = span(t, MOVE[0], MOVE[1])
  const placed = t >= PLACED
  const arms = { ingest: lifting("ingest", t), transform: lifting("transform", t), export: lifting("export", t) }
  const trays = Array.from({ length: 6 }, (_, stop): Tray => {
    const step = (Object.keys(steps) as Step[]).find((name) => STOP[name] === stop)
    return {
      at: along((stop + move) * STEP),
      z: BELT,
      alpha: 1,
      // The last one got its check mark at the end of the loop before.
      done: stop === STOP.approve ? 6 : stop + (placed ? Math.max(0.01, span(t, PLACED, 0.22)) : 0),
      adding: step && !placed ? { step, z: arms[step].hand[2] - HELD } : undefined,
    }
  })
  trays[STOP.export].done += span(t, STAMPED, 0.98)
  // A new, empty tray drops in once the first has moved on.
  if (t > 0.74)
    trays.push({ at: stopAt(0), z: BELT + (1 - span(t, 0.74, 0.91)) * 1.1, alpha: span(t, 0.74, 0.82), done: 0 })
  return {
    travelled: move * STEP,
    trays,
    hands: { intent: writing(STOP.intent, t), rules: writing(STOP.rules, t), approve: stamping(t) },
    arms,
    trucks: trucks(t),
  }
}

/** A numbered label. Its text is never under 11px on the screen. */
function label({ text, short, at, shortAt }: (typeof LABELS)[number], i: number) {
  const [cx, cy] = isSmall() ? shortAt : at
  const words = isSmall() ? short : text
  const size = Math.max(15, 11 / scale)
  ctx.font = font(size)
  const w = ctx.measureText(words).width + size * 3
  const h = size * 2
  const left = cx - w / 2
  rounded(left, cy - h / 2 + 3, w, h, h / 2, ink, 0)
  rounded(left, cy - h / 2, w, h, h / 2, "#fff", 1.4)
  circle([left + h / 2, cy], size * 0.72, ink, 0)
  ctx.textBaseline = "middle"
  ctx.textAlign = "center"
  ctx.fillStyle = "#fff"
  ctx.fillText(`${i + 1}`, left + h / 2, cy + 1)
  ctx.textAlign = "left"
  ctx.fillStyle = ink
  ctx.fillText(words, left + size * 2.05, cy + 1)
}

function drawMoment({ travelled, trays, hands, arms, trucks }: Moment) {
  drawInOrder([
    ...belts(travelled),
    ...trays.map(trayThing),
    ...(["intent", "rules", "approve"] as const).flatMap((who) => [person(STOP[who]), reaching(STOP[who], hands[who])]),
    ...(Object.keys(steps) as Step[]).flatMap((step) => [machine(step, arms[step]), ...robotThings(step, arms[step])]),
    ...trucks.flatMap(truck),
  ])
  LABELS.forEach(label)
}

// ---------- Running it. ----------

/** Draws the factory on a canvas and keeps it sized. It only draws frames while playing and in view. */
export function mountFactory(canvas: HTMLCanvasElement) {
  const still = document.createElement("canvas")
  layer = document.createElement("canvas").getContext("2d")!
  let elapsed = 0
  let last = 0
  let request = 0
  let playing = false
  let inView = true

  const prepare = (target: HTMLCanvasElement) => {
    ctx = target.getContext("2d")!
    const ratio = canvas.width / WIDTH
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    if (target === canvas) ctx.drawImage(still, 0, 0)
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
    ctx.lineJoin = ctx.lineCap = "round"
  }
  const draw = () => {
    if (!canvas.clientWidth) return
    prepare(canvas)
    drawMoment(momentAt(elapsed))
  }
  const tick = (now: number) => {
    elapsed += Math.min(50, now - last)
    last = now
    draw()
    request = requestAnimationFrame(tick)
  }
  const update = () => {
    cancelAnimationFrame(request)
    if (!playing || !inView || document.hidden) return
    last = performance.now()
    request = requestAnimationFrame(tick)
  }
  const resize = () => {
    const width = canvas.clientWidth
    if (!width) return
    const density = Math.min(2, window.devicePixelRatio || 1)
    scale = width / WIDTH
    canvas.width = still.width = layer.canvas.width = Math.round(width * density)
    canvas.height = still.height = layer.canvas.height = Math.round((width * density * HEIGHT) / WIDTH)
    prepare(still)
    drawStill()
    draw()
  }

  const sizes = new ResizeObserver(resize)
  sizes.observe(canvas)
  const views = new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting
    update()
  })
  views.observe(canvas)
  document.addEventListener("visibilitychange", update)
  // The lettering is redrawn once its font has loaded.
  void document.fonts.load(font(16)).then(resize)

  return {
    setPlaying(next: boolean) {
      playing = next
      update()
    },
    destroy() {
      cancelAnimationFrame(request)
      sizes.disconnect()
      views.disconnect()
      document.removeEventListener("visibilitychange", update)
    },
  }
}
