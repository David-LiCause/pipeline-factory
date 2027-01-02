// The overview graphic's drawing: an isometric factory, drawn on a canvas in code. Trays move from left
// to right, and each stop adds one thing to the pipeline on its tray. FactoryGraphic.tsx puts it on the
// page. The colors are described in DESIGN.md, Overview graphic.
//
// It is a still draft. Layout says where things are, the parts only know how to draw themselves, and a
// Moment says what is happening. To animate it, write momentAt and set animated to true.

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

/** The belt: up the left wing, round the corner and down the right wing. */
const START = 11.25
const CORNER = 8.25 // how far along the route the corner is
const STEP = 3.3 // from one stop to the next
const STOP = { intent: 0, ingest: 1, rules: 2, transform: 3, export: 4, approve: 5, truck: 6 }

function along(distance: number): Flat {
  return distance < CORNER ? [3, START - distance] : [3 + distance - CORNER, 3]
}
const stopAt = (stop: number) => along(stop * STEP)

/** The four steps on the main page. On small screens a label is short, bigger and at its second place. */
const LABELS: { text: string; short: string; at: Flat; shortAt: Flat }[] = [
  { text: "Human: define intent", short: "Intent", at: [118, 200], shortAt: [116, 246] },
  { text: "AI: build ingest", short: "Ingest", at: [278, 134], shortAt: [206, 152] },
  { text: "Human: define business rules", short: "Rules", at: [440, 48], shortAt: [430, 62] },
  { text: "AI: build transform and export", short: "Transform, export", at: [770, 122], shortAt: [770, 152] },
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
const isSmall = () => scale < 0.55

// ---------- Drawing. x runs down and right, y down and left, z up. ----------

const project = (x: number, y: number, z = 0): Flat => [
  ORIGIN[0] + (x - y) * 0.866 * UNIT,
  ORIGIN[1] + (x + y) * 0.5 * UNIT - z * UNIT,
]
const mix = (a: number, b: number, t: number) => a + (b - a) * t

function paint(fill: string | null, width = 1.2) {
  if (fill) {
    ctx.fillStyle = fill
    ctx.fill()
  }
  if (width) {
    ctx.strokeStyle = ink
    ctx.lineWidth = width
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
  ctx.lineWidth = width
  ctx.stroke()
}
function limb(points: Point[], width: number, color: string) {
  line(points, width + 2.4)
  line(points, width, color)
}
function box(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, tone: Tone, width?: number) {
  facingLeft(x0, x1, y1, z0, z1, tone[1], width)
  facingRight(x1, y0, y1, z0, z1, tone[2], width)
  slab(x0, y0, x1, y1, z1, tone[0], width)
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
const planes = {
  left: [0.866, 0.5, 0, 1],
  right: [0.866, -0.5, 0, 1],
  across: [0.866, -0.5, 0.866, 0.5], // on the floor, reading up and to the right
} as const
const font = (size: number) => `600 ${size}px Inter, system-ui, sans-serif`
/** Draws flat on a surface, around a point. */
function drawOn(plane: keyof typeof planes, at: Point, draw: () => void) {
  const [a, b, c, d] = planes[plane]
  ctx.save()
  ctx.translate(...project(...at))
  ctx.transform(a, b, c, d, 0, 0)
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
/** Open strokes around the current point, such as an icon. */
function strokes(lines: Flat[][], width: number, color = ink) {
  for (const points of lines) {
    trace(points)
    ctx.strokeStyle = color
    ctx.lineWidth = width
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
      for (let d = -0.7 + (travelled % 0.7); d < to; d += 0.7) {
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
function product(step: Step, x: number, y: number, z: number) {
  const tone = steps[step]
  if (step === "ingest") {
    cylinder(x, y, z, z + 0.24, 0.24, tone)
    cylinder(x, y, z + 0.24, z + 0.48, 0.24, tone)
    return
  }
  box(x - 0.24, y - 0.24, z, x + 0.24, y + 0.24, z + 0.48, tone, 1.1)
  if (step === "export") {
    slab(x - 0.06, y - 0.24, x + 0.06, y + 0.24, z + 0.48, "#fff", 0.9)
    facingLeft(x - 0.06, x + 0.06, y + 0.24, z + 0.26, z + 0.48, "#fff", 0.9)
  }
}

/** A tray after some of its stops: 1 is the README, 2 ingest, 3 the rules, 4 transform, 5 export, 6 approved. */
function drawTray(done: number, x: number, y: number, z: number) {
  const top = z + 0.14
  const has = (stop: number) => done > stop
  box(x - 0.75, y - 0.75, z, x + 0.75, y + 0.75, top, tray)
  const spot = (step: Step): Point => [x + SPOT[step][0], y + SPOT[step][1], top]
  if (has(STOP.transform)) line([spot("ingest"), spot("transform")], 3)
  if (has(STOP.export)) line([spot("transform"), spot("export")], 3)
  for (const step of ["transform", "ingest", "export"] as const) if (has(STOP[step])) product(step, ...spot(step))
  if (has(STOP.intent)) {
    slab(x - 0.02, y - 0.02, x + 0.68, y + 0.68, top, "#fff", 1.1)
    for (const dy of [0.14, 0.33, 0.52]) {
      const from = has(STOP.rules) ? 0.26 : 0.1
      line([[x + from, y + dy, top], [x + 0.56, y + dy, top]], 1.5, palette.paperLine)
      if (has(STOP.rules)) line([[x + 0.08, y + dy, top], [x + 0.16, y + dy, top]], 3.4, approved[1])
    }
  }
  if (has(STOP.approve)) check(...project(x, y, top + 1.2), 13)
}
function check(x: number, y: number, size: number) {
  circle([x, y], size, approved[1], 1.4)
  const s = size / 11
  strokes([[[x - 5 * s, y], [x - 1.5 * s, y + 4 * s], [x + 5.5 * s, y - 4 * s]]], 2.6 * s, "#fff")
}
function trayThing(done: number, [x, y]: Flat, z = BELT, draw = () => drawTray(done, x, y, z)): Thing {
  return { bounds: [x - 0.75, y - 0.75, z, x + 0.75, y + 0.75, z + 0.6], draw }
}

/** A person beside the belt, with one hand out. */
function person(stop: number, hand: Point): Thing {
  const { at, bounds, left } = beside(stop)
  const [x, y] = at(0, 1.5)
  const side = left ? 1 : -1 // the side of the body the hand is on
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
      const shoulder = arm(0.26, 1.35)
      const elbow: Point = [mix(shoulder[0], hand[0], 0.5), mix(shoulder[1], hand[1], 0.5), Math.min(1.2, hand[2])]
      limb([shoulder, elbow, hand], 6, tray[1])
      circle(project(...hand), 4.5, palette.skin)
    },
  }
}

/** A page in someone's hand. With rules, its lines are ticked. */
function page(hand: Point, rules: boolean): Thing {
  const [x, y, z] = hand
  return {
    bounds: [x - 0.3, y - 0.3, 1.31, x + 0.3, y + 0.3, z + 1],
    draw() {
      const [cx, cy] = project(...hand)
      ctx.save()
      ctx.translate(cx + 8, cy - 10)
      ctx.rotate(0.12)
      rounded(-15, -19, 30, 38, 3, "#fff", 1.3)
      for (const d of [-9, 0, 9]) {
        strokes([[[rules ? -2 : -9, d], [9, d]]], 2, palette.paperLine)
        if (rules) strokes([[[-10, d], [-8, d + 2], [-5, d - 3]]], 2, approved[1])
      }
      ctx.restore()
      circle([cx - 4, cy + 3], 4.5, palette.skin)
    },
  }
}
function stamp([x, y, z]: Point): Thing {
  return {
    bounds: [x - 0.25, y - 0.25, 1.31, x + 0.25, y + 0.25, z + 0.3],
    draw: () => box(x - 0.2, y - 0.2, z - 0.34, x + 0.2, y + 0.2, z - 0.12, approved, 1.1),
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

/** The machine a robot takes its step's product from. */
function machine(step: Step): Thing {
  const { at, bounds, box, front } = beside(STOP[step])
  const tone = steps[step]
  return {
    bounds: bounds(-1.3, 0.1, 0, 0.9, 1, 3),
    draw() {
      box(-1.3, 0.1, 0, 0.9, 1, 2.15, tone, 1.4)
      front(-1.05, 0.65, 1, 0.7, 1.85, tone[0])
      for (const z of [0.98, 1.27, 1.56]) line([[...at(-0.9, 1), z], [...at(0.5, 1), z]], 2, tone[2])
      for (const aside of [-0.75, -0.2, 0.35]) product(step, ...at(aside, 0.55), 2.15)
    },
  }
}

/** A robot and its arm, which holds the step's product until it is on the tray. */
function robotThings(step: Step, { hand, holding }: Arm): Thing[] {
  const { at, bounds, box: boxBeside, front } = beside(STOP[step])
  return [
    {
      bounds: bounds(0.8, 1.1, 0, 1.7, 1.9, 1.3),
      draw() {
        boxBeside(0.8, 1.1, 0, 1.7, 1.9, 1.3, robot)
        front(0.91, 1.59, 1.9, 0.68, 1.16, ink)
        for (const aside of [1.1, 1.4]) line([[...at(aside, 1.9), 0.83], [...at(aside, 1.9), 1.01]], 3.4, palette.robotEye)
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
        if (holding) product(step, hx, hy, hz - 0.64)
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

/** The truck faces main. A loaded one carries a finished tray. */
function truck(x: number, loaded: boolean): Thing[] {
  const y = stopAt(STOP.truck)[1]
  const wheel = (wx: number) =>
    drawOn("left", [wx, y + 0.86, GROUND + 0.32], () => {
      circle([0, 0], 12, palette.tire)
      circle([0, 0], 5, "#fff")
    })
  const parts: Thing[] = [
    {
      bounds: [x - 1, y - 0.86, GROUND, x + 1, y + 0.86, BELT],
      draw() {
        slab(x - 1.1, y - 0.8, x + 2.2, y + 1.05, GROUND, palette.curb, 0)
        box(x - 1, y - 0.86, 0.3, x + 1, y + 0.86, BELT, yellow)
        wheel(x - 0.5)
      },
    },
    {
      bounds: [x + 1.02, y - 0.86, GROUND, x + 2.2, y + 0.86, 1.65],
      draw() {
        box(x + 1.02, y - 0.86, 0.05, x + 2.2, y + 0.86, 1.65, metal)
        facingLeft(x + 1.3, x + 2, y + 0.86, 0.85, 1.42, palette.glass)
        facingRight(x + 2.2, y - 0.68, y + 0.68, 0.85, 1.42, palette.glass)
        wheel(x + 1.62)
      },
    },
  ]
  if (loaded) parts.push(trayThing(6, [x, y]))
  return parts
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

type Arm = { hand: Point; holding: boolean }
type Moment = {
  travelled: number // how far the belt has moved
  trays: { at: Flat; done: number }[]
  hands: { intent: Point; rules: Point; approve: Point }
  arms: Record<Step, Arm>
  truck: { x: number; loaded: boolean }
}

/** Above where a step's product goes on its tray. */
function over(step: Step, z: number): Point {
  const [x, y] = stopAt(STOP[step])
  return [x + SPOT[step][0], y + SPOT[step][1], z]
}
/** In front of the person at a stop. */
function reach(stop: number, aside: number, out: number, z: number): Point {
  return [...beside(stop).at(aside, out), z]
}

/** The whole story in one picture. It is also what readers with reduced motion see. */
const still: Moment = {
  travelled: 0,
  // Each tray has everything from the stops before it. The approved one has its check mark too.
  trays: [0, 1, 2, 3, 4, 6].map((done, stop) => ({ at: stopAt(stop), done })),
  hands: {
    intent: reach(STOP.intent, -0.1, 2.3, 1.75),
    rules: reach(STOP.rules, -0.1, 2.3, 1.75),
    approve: reach(STOP.approve, 0.4, 2.2, 1.95),
  },
  arms: {
    ingest: { hand: over("ingest", 2.3), holding: true },
    transform: { hand: over("transform", 2.3), holding: true },
    export: { hand: over("export", 2.3), holding: true },
  },
  truck: { x: stopAt(STOP.truck)[0], loaded: true },
}

/** Whether the factory moves. While it doesn't, the page shows no pause button. */
export const animated = false
/** What is happening at a time, in ms. Until it is animated, always the same. */
const momentAt = (_time: number): Moment => still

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

function drawMoment({ travelled, trays, hands, arms, truck: { x, loaded } }: Moment) {
  drawInOrder([
    ...belts(travelled),
    ...trays.map(({ at, done }) => trayThing(done, at)),
    person(STOP.intent, hands.intent),
    page(hands.intent, false),
    person(STOP.rules, hands.rules),
    page(hands.rules, true),
    person(STOP.approve, hands.approve),
    stamp(hands.approve),
    ...(Object.keys(steps) as Step[]).flatMap((step) => [machine(step), ...robotThings(step, arms[step])]),
    ...truck(x, loaded),
  ])
  LABELS.forEach(label)
}

// ---------- Running it. ----------

/** Draws the factory on a canvas and keeps it sized. It only animates while playing and in view. */
export function mountFactory(canvas: HTMLCanvasElement) {
  const still = document.createElement("canvas")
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
    if (!playing || !inView) return
    last = performance.now()
    request = requestAnimationFrame(tick)
  }
  const resize = () => {
    const width = canvas.clientWidth
    if (!width) return
    const density = Math.min(2, window.devicePixelRatio || 1)
    scale = width / WIDTH
    canvas.width = still.width = Math.round(width * density)
    canvas.height = still.height = Math.round((width * density * HEIGHT) / WIDTH)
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
    },
  }
}
