// The overview graphic's drawing: an isometric factory, drawn on a canvas in code. People work along the
// left side and robots along the right. The belt snakes between them, and each of them adds something to
// the pipeline on a tray. FactoryGraphic.tsx puts it on the page. The colors are described in DESIGN.md,
// Overview graphic.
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
/** What the robots do. Profiling adds questions to the README, not a part of the pipeline. */
type Job = Step | "profile"
type Person = "intent" | "rules" | "approve"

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
  humanSide: ["#d5e8c4", "#3f7f5f"], // the floor and its lettering
  aiSide: ["#d3e2ee", "#4a7396"],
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
  yellow: ["#ffe7a8", "#f7cd62", "#e8b64a"] as Tone, // profiling, the truck bed and hard hats
  approved: ["#8fe0ae", "#2fae63", "#1f7f47"] as Tone,
  skin: "#f0b48f",
  trousers: "#39506b",
  paperLine: "#7a8a86",
  tire: "#24332f",
}
const { ink, steps, tray, metal, robot, yellow, approved } = palette
const jobs: Record<Job, Tone> = { ingest: steps.ingest, profile: yellow, transform: steps.transform, export: steps.export }

// ---------- Layout: where everything is. ----------

const WIDTH = 1200
const HEIGHT = 850
const UNIT = 37
const ORIGIN: Flat = [672, 178] // the building's back corner, on the canvas
const GROUND = -0.35 // the floor is at 0
const BELT = 0.7
const WALL = 4.3
const BENCH = 0.85 // the top of a robot's bench

const ROOM: Flat = [12.5, 14.4]
const ISLAND = { back: -1.6, right: 14, front: 18.6 }
const MAIN = [15, 17.4] // the road called main, along the front

const PERIOD = 6400 // ms for one loop: every tray is worked on, then moves one stop

// The belt goes back and forth between the two sides, and the work happens where it turns.
const HUMANS = 3 // x, where it passes the people
const ROBOTS = 9 // x, where it passes the robots
const STEP = 3 // from one stop to the next
const ROUTE: Flat[] = [
  [HUMANS, 1.2], [HUMANS, 2.7], [ROBOTS, 2.7], [ROBOTS, 5.7], [HUMANS, 5.7],
  [HUMANS, 8.7], [ROBOTS, 8.7], [ROBOTS, 11.7], [HUMANS, 11.7], [HUMANS, 16.2],
]
const LENGTHS = ROUTE.slice(1).map(([x, y], i) => Math.abs(x - ROUTE[i][0]) + Math.abs(y - ROUTE[i][1]))
const CORNERS = LENGTHS.slice(0, -1).map((_, i) => LENGTHS.slice(0, i + 1).reduce((a, b) => a + b))

/** Everything that is added to a tray, in order, and the stop where it happens. */
const WORK = ["intent", "ingest", "profile", "rules", "transform", "export", "approve"] as const
const STOP = { intent: 0, ingest: 3, profile: 3, rules: 6, transform: 9, export: 9, approve: 12, truck: 13 }

function along(distance: number): Flat {
  let left = distance
  let i = 0
  while (i < LENGTHS.length - 1 && left > LENGTHS[i]) left -= LENGTHS[i++]
  const [[ax, ay], [bx, by]] = [ROUTE[i], ROUTE[i + 1]]
  const part = left / LENGTHS[i]
  return [mix(ax, bx, part), mix(ay, by, part)]
}
const stopAt = (stop: number) => along(stop * STEP)

/** The five steps on the main page. On small screens a label is short, bigger and at its second place. */
const LABELS: { text: string; short: string; at: Flat; shortAt: Flat }[] = [
  { text: "Human: define intent", short: "Intent", at: [450, 112], shortAt: [470, 90] },
  { text: "AI: build ingest and profile", short: "Ingest, profile", at: [1040, 522], shortAt: [1020, 535] },
  { text: "Human: define business rules", short: "Rules", at: [270, 205], shortAt: [285, 190] },
  { text: "AI: build transform and export", short: "Transform, export", at: [915, 622], shortAt: [890, 675] },
  { text: "Human: review and merge", short: "Review", at: [135, 392], shortAt: [125, 335] },
]

/** A spot beside a person. `aside` runs along the belt and `out` away from the wall. */
function beside(who: Person) {
  const [, y] = stopAt(STOP[who])
  return {
    at: (aside: number, out: number): Flat => [out, y + aside],
    bounds: (a0: number, o0: number, z0: number, a1: number, o1: number, z1: number): Bounds => [
      o0, y + a0, z0, o1, y + a1, z1,
    ],
  }
}
/** The second robot at each stop. It works a little after the first. */
const isSecond = (job: Job) => job === "profile" || job === "export"
/** Where a job's robot stands. Two robots share a stop, one on each side of it. */
function robotAt(job: Job): Flat {
  return [ROBOTS + 1.5, stopAt(STOP[job])[1] + (isSecond(job) ? 1.25 : -1.25)]
}

// Set when the graphic is mounted: the page only ever has one.
let ctx: CanvasRenderingContext2D
let scale = 1
let layer: CanvasRenderingContext2D // for things that fade
let thin = 1 // scales line widths, for things that are still growing
const isSmall = () => scale < 0.55

// ---------- Drawing. x runs down and right, y down and left, z up. ----------

const project = (x: number, y: number, z = 0): Flat => [
  ORIGIN[0] + (x - y) * 0.866 * UNIT,
  ORIGIN[1] + (x + y) * 0.5 * UNIT - z * UNIT,
]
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
  facingLeft(x0, x1, y1, z0, z1, tone[1], width)
  facingRight(x1, y0, y1, z0, z1, tone[2], width)
  slab(x0, y0, x1, y1, z1, tone[0], width)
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
  down: [[1, 0, 0], [0, 1, 0]], // on the floor, reading down and to the right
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

/** A square with rounded corners. */
function island(z: number, fill: string, width: number) {
  const { back, right, front } = ISLAND
  const r = 1.5
  const centers: Flat[] = [[right - r, front - r], [back + r, front - r], [back + r, back + r], [right - r, back + r]]
  const edge = centers.flatMap(([x, y], corner) =>
    Array.from({ length: 11 }, (_, i): Point => {
      const angle = ((corner + i / 10) * Math.PI) / 2
      return [x + r * Math.cos(angle), y + r * Math.sin(angle), z]
    }),
  )
  poly(edge, fill, width)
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
  const { back, right } = ISLAND
  const [from, to] = MAIN
  slab(back, from, right, to, GROUND, palette.road)
  slab(back, from, right, from + 0.3, GROUND, palette.curb, 0)
  const middle = (from + to) / 2
  for (const x of [5.4, 7, 11.4]) slab(x, middle - 0.07, x + 0.9, middle + 0.07, GROUND, "#fff", 0)
  textOn("down", "main", [9.6, middle, GROUND], 40, "#fff")
}

function building() {
  const [width, depth] = ROOM
  const [b, r, l] = [-0.3, width + 0.3, depth + 0.3] // the base's back, right and left edges
  box(b, b, GROUND, r, l, 0, palette.base, 1.4)
  // The floor shows whose side is whose.
  slab(0, 0, width, depth, 0, palette.floor)
  slab(0, 0, HUMANS - 1, depth, 0, palette.humanSide[0], 0)
  slab(ROBOTS + 1, 0, width, depth, 0, palette.aiSide[0], 0)
  for (let x = 1; x < width; x++) line([[x, 0, 0], [x, depth, 0]], 0.7, palette.tile)
  for (let y = 1; y < depth; y++) line([[0, y, 0], [width, y, 0]], 0.7, palette.tile)
  textOn("across", "HUMANS", [0.85, 3.45, 0], 24, palette.humanSide[1])
  textOn("across", "AI", [11.25, 13.45, 0], 40, palette.aiSide[1])
  // The walls
  facingRight(0, 0, depth, 0, WALL, palette.wallLeft)
  facingLeft(0, width, 0, 0, WALL, palette.wallRight)
  facingLeft(b, 0, l, 0, WALL, palette.wallEnd[0])
  facingRight(0, depth, l, 0, WALL, palette.wallEnd[1])
  facingRight(r, b, 0, 0, WALL, palette.wallEnd[1])
  facingLeft(width, r, 0, 0, WALL, palette.wallEnd[0])
  poly([[b, b, WALL], [r, b, WALL], [r, 0, WALL], [0, 0, WALL], [0, l, WALL], [b, l, WALL]], palette.wallTop, 1.4)
}

/** A framed board on the people's wall. y runs from right to left. */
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
  tree(-1, 12.2, 4.4)
  tree(-0.9, 13.7, 3.3)
  road()
  building()

  // What the pipeline is for: a target
  board(0.5, 2.9, () => {
    for (const [r, fill] of [[32, "#fff"], [22, yellow[1]], [11, "#fff"]] as const) circle([0, 0], r, fill, 1.6)
    circle([0, 0], 4, ink, 0)
    strokes([[[0, 0], [27, -27]], [[27, -27], [27, -34]], [[27, -27], [34, -27]]], 3)
  })
  // The business rules: a checklist
  board(5.1, 8.3, () => {
    for (const y of [-23, 0, 23]) {
      rounded(-46, y - 8, 16, 16, 3, "#fff", 1.6)
      strokes([[[-42, y], [-39, y + 4], [-33, y - 5]]], 2.6, approved[2])
      strokes([[[-18, y], [y ? 42 : 26, y]]], 4, palette.paperLine)
    }
  })
  // The review: a check mark
  board(10.9, 13.3, () => {
    circle([0, 0], 29, approved[1], 1.6)
    strokes([[[-13, 1], [-4, 11], [14, -10]]], 6, "#fff")
  })
  pipelineSigns()

  // Shadows under the belt
  for (const [x0, y0, x1, y1] of BELTS) slab(x0 + 0.15, y0 + 0.3, x1 + 0.25, Math.min(y1 + 0.3, ROOM[1]), 0, palette.floorShadow, 0)

  tree(13.3, -0.8, 3.4)
  tree(13.4, 0.8, 2.6)
  rock(13.4, 13.4, 1)
  rock(2.4, 18.1, 0.9)
  rock(11.9, 18.1, 0.8)
  for (const [x, y] of [[13.4, 4.6], [13.5, 8.4], [13.2, 11.2], [5, 18], [8.6, 18.1], [-0.9, 18]]) tuft(x, y)
}

// ---------- The parts. Each draws itself where it is told to. ----------

/** What a pipeline is made of, in order, on the back wall. On phones the names are left out. */
function pipelineSigns() {
  const [width, gap] = [3.1, 0.7]
  ;(Object.keys(steps) as Step[]).forEach((step, i) => {
    const x = 1.15 + i * (width + gap)
    if (i) {
      line([[x - gap, 0, 2.55], [x - 0.08, 0, 2.55]], 2)
      line([[x - 0.25, 0, 2.7], [x - 0.08, 0, 2.55], [x - 0.25, 0, 2.4]], 2)
    }
    facingLeft(x, x + width, 0, 2.12, 2.98, steps[step][0])
    drawOn("left", [x + width / 2, 0, 2.54], () => {
      const name = isSmall() ? "" : step[0].toUpperCase() + step.slice(1)
      ctx.font = font(17)
      ctx.textBaseline = "middle"
      ctx.fillStyle = ink
      const start = -(ctx.measureText(name).width + (name ? 22 : 14)) / 2
      ctx.fillText(name, start + 22, 0)
      ctx.translate(start + 7, 0)
      const size = name ? 0.55 : 0.85
      strokes(ICON[step].map((points) => points.map(([x, y]): Flat => [x * size, y * size])), 2)
    })
  })
}

const SLAT = STEP / 5 // between slats: a whole number of them fit in a step, so the loop has no jump
/** One belt for each straight part of the route. Those along the two sides include the corners. */
const BELTS = LENGTHS.map((_, i): [number, number, number, number] => {
  const [[ax, ay], [bx, by]] = [ROUTE[i], ROUTE[i + 1]]
  const half = 0.85
  if (ax !== bx) return [Math.min(ax, bx) + half, ay - half, Math.max(ax, bx) - half, ay + half]
  const last = i === LENGTHS.length - 1
  return [ax - half, ay - half, ax + half, last ? MAIN[0] + 0.25 : by + half]
})
function belts(travelled: number): Thing[] {
  return BELTS.map(([x0, y0, x1, y1], i) => ({
    bounds: [x0, y0, 0, x1, y1, BELT],
    draw() {
      const end = Math.min(y1, ROOM[1]) - 0.15
      const feet: Flat[] = [[x0 + 0.15, end], [x1 - 0.15, end], [x1 - 0.15, y0 + 0.3]]
      for (const [x, y] of feet) box(x - 0.08, y - 0.08, 0, x + 0.08, y + 0.08, 0.45, metal, 1)
      box(x0, y0, 0.4, x1, y1, BELT, palette.belt, 1.4)
      // Slats that travel with the trays
      const from = i ? CORNERS[i - 1] + 0.86 : -0.84
      const to = i < CORNERS.length ? CORNERS[i] - 0.86 : CORNERS[i - 1] + MAIN[0] + 0.24 - ROUTE[i][1]
      for (let d = (travelled % SLAT) - 2 * SLAT; d < to; d += SLAT) {
        if (d < from) continue
        const [x, y] = along(d)
        const [dx, dy] = ROUTE[i][0] === ROUTE[i + 1][0] ? [0.72, 0] : [0, 0.72]
        line([[x - dx, y - dy, BELT], [x + dx, y + dy, BELT]], 0.9, palette.slat)
      }
    },
  }))
}

// What each job adds to a tray. Steps sit at three of its corners, and a profile goes into the README at the front.
const SPOT: Record<Job, Flat> = { ingest: [-0.4, 0.36], profile: [0.33, 0.33], transform: [-0.4, -0.4], export: [0.36, -0.4] }

/** What a job makes: raw data as a stack of discs, a profile as a bar chart, models as a cube and an export as a parcel. */
function product(step: Job, x: number, y: number, z: number, size = 1) {
  const r = 0.24 * size
  const tone = jobs[step]
  if (step === "profile") {
    const bar = (2 * r) / 3
    for (const [i, height] of [0.9, 2, 1.4].entries())
      box(x - r, y - r + i * bar, z, x + r, y - r + (i + 1) * bar, z + height * r, tone, 1.1)
    return
  }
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
 * A tray after some of the work, counted in the order of WORK: 1 is the README, then ingest, and so on.
 * Part of the way through, a line or check mark is still growing. `adding` is what the arms are lowering
 * onto the tray, and how high it is.
 */
type Tray = { at: Flat; z: number; alpha: number; done: number; adding?: Partial<Record<Job, number>> }
function drawTray({ at: [x, y], z, done, adding }: Tray) {
  const top = z + 0.14
  const progress = (work: (typeof WORK)[number]) => clamp(done - WORK.indexOf(work))
  box(x - 0.75, y - 0.75, z, x + 0.75, y + 0.75, top, tray)
  if (progress("intent")) sheet(sheetOn([x, y], top), progress("rules") ? "rules" : progress("profile") ? "questions" : "plain", 1)
  const spot = (step: Job): Point => [x + SPOT[step][0], y + SPOT[step][1], top]
  for (const [from, to] of [["ingest", "transform"], ["transform", "export"]] as const) {
    const [a, b] = [spot(from), spot(to)]
    const grown = progress(to)
    if (grown) line([a, [mix(a[0], b[0], grown), mix(a[1], b[1], grown), top]], 3)
  }
  const depth = (step: Step) => project(...spot(step))[1]
  for (const step of (["transform", "ingest", "export"] as Step[]).sort((a, b) => depth(a) - depth(b))) {
    const [sx, sy] = spot(step)
    const lowered = adding?.[step]
    if (progress(step)) product(step, sx, sy, top)
    else if (lowered !== undefined) product(step, sx, sy, lowered)
  }
  // A profile sinks into the README, and leaves its questions there.
  const profiled = progress("profile")
  const [px, py] = spot("profile")
  if (!profiled && adding?.profile !== undefined) product("profile", px, py, adding.profile)
  else if (profiled && profiled < 1) growing(1 - profiled, () => product("profile", px, py, top, 1 - profiled))
  const approval = progress("approve")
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
/** The README. `flat` is 0 when it is held up and 1 when it lies on a tray. Open questions show as yellow dots, and rules as ticks. */
function sheet(corners: Flat[], marks: "plain" | "questions" | "rules", flat: number) {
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
    const from = marks !== "plain" ? mix(0.433, 0.4, flat) : mix(0.2, 0.171, flat)
    strokes([[at(from, v), at(mix(0.8, 0.829, flat), v)]], mix(2, 1.5, flat), palette.paperLine)
    if (marks === "questions") circle(at(0.22, v), 2.6, yellow[1], 0.9)
    if (marks !== "rules") continue
    const tick = [
      at(mix(0.167, 0.143, flat), v),
      at(mix(0.233, 0.2, flat), v + 0.053 * (1 - flat)),
      at(mix(0.333, 0.257, flat), v - 0.079 * (1 - flat)),
    ]
    strokes([tick], mix(2, 3.4, flat), approved[1])
  }
}

/** A person beside the belt. Their other arm is a part of its own, because it reaches over the tray. */
function person(who: Person): Thing {
  const { at, bounds } = beside(who)
  const [x, y] = at(0, 1.5)
  return {
    bounds: bounds(-0.4, 1.1, 0, 0.4, 1.9, 2.1),
    draw() {
      const [cx, cy] = project(x, y)
      ctx.beginPath()
      ctx.ellipse(cx - 5, cy, 17, 7, 0, 0, 7)
      paint(palette.floorShadow, 0)
      for (const d of [-5, 5]) rounded(cx + d - 4.5, cy - 27, 9, 29, 3, palette.trousers)
      limb([[x - 0.3, y + 0.3, 1.3], [x - 0.42, y + 0.42, 0.85]], 6, tray[1])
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
function reaching(who: Person, hand: Hand): Thing {
  const { at, bounds } = beside(who)
  const [x, y] = at(0, 1.5)
  const [hx, hy, hz] = hand.at
  const over = hx > 2.2 // over the tray, or still behind the belt
  return {
    bounds: over ? bounds(-0.5, 1.95, 1.31, 0.7, 3.6, 2.6) : bounds(-0.5, 1.91, 0, 0.5, 2.2, 2.1),
    draw() {
      const shoulder: Point = [x + 0.26, y - 0.26, 1.35]
      const elbow: Point = [mix(shoulder[0], hx, 0.5), mix(shoulder[1], hy, 0.5), Math.min(1.2, hz)]
      limb([shoulder, elbow, hand.at], 6, tray[1])
      const [cx, cy] = project(...hand.at)
      if (who === "approve") {
        circle([cx, cy], 4.5, palette.skin)
        box(hx - 0.2, hy - 0.2, hz - 0.34, hx + 0.2, hy + 0.2, hz - 0.12, approved, 1.1)
        return
      }
      if (hand.size) {
        const held = [[-15, -19], [15, -19], [15, 19], [-15, 19]].map(([a, b]): Flat => [
          cx + hand.size * (8 + a * 0.9928 - b * 0.1197),
          cy + hand.size * (-10 + a * 0.1197 + b * 0.9928),
        ])
        const lying = sheetOn(stopAt(STOP[who]), BELT + 0.14)
        const corners = held.map(([a, b], i): Flat => [mix(a, lying[i][0], hand.landed), mix(b, lying[i][1], hand.landed)])
        growing(hand.size, () => sheet(corners, who === "rules" ? "rules" : "plain", hand.landed))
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

const STOCK = 0.6 // between the products on a bench

/** The bench a robot takes its products from. After one is taken, the others move up as a new one comes. */
function bench(step: Job, { taken, refilled }: Arm): Thing {
  const [x, y] = robotAt(step)
  const [x0, x1] = [x + 0.5, x + 1.4]
  return {
    bounds: [x0, y - 1.15, 0, x1, y + 1.15, 1.35],
    draw() {
      box(x0, y - 1.15, 0, x1, y + 1.15, BENCH, jobs[step], 1.4)
      facingRight(x1, y - 1, y + 1, 0.13, 0.72, jobs[step][0], 1)
      if (!isSmall()) textOn("right", step[0].toUpperCase() + step.slice(1), [x1, y, 0.41], 14)
      const items = taken ? [-1, 0, 1] : [0, 1, 2]
      for (const i of items) {
        const size = i < 0 ? refilled : 1
        const place = i + (taken ? refilled : 0)
        if (size) growing(size, () => product(step, x + 0.95, y + (place - 1) * STOCK, BENCH, size))
      }
    },
  }
}

const HELD = 0.64 // from the end of an arm down to the bottom of what it holds
/** A robot's arm. It takes a product from the machine and holds it until it is over the next tray. */
type Arm = { hand: Point; holding: boolean; taken: boolean; refilled: number; blink: number }
function robotThings(step: Job, { hand, holding, blink }: Arm): Thing[] {
  const [x, y] = robotAt(step)
  const face = y + 0.45
  return [
    {
      bounds: [x - 0.4, y - 0.45, 0, x + 0.4, face, 1.3],
      draw() {
        box(x - 0.4, y - 0.45, 0, x + 0.4, face, 1.3, robot)
        facingLeft(x - 0.31, x + 0.31, face, 0.68, 1.16, ink)
        const eye = 0.09 * (1 - blink)
        for (const dx of [-0.14, 0.14]) line([[x + dx, face, 0.92 - eye], [x + dx, face, 0.92 + eye]], 3.4, palette.robotEye)
      },
    },
    {
      bounds: [ROBOTS - 0.8, y - 1.2, 1.36, x + 1.4, y + 1.2, 3.6],
      draw() {
        // Two equal links, with the elbow bent upwards.
        const shoulder: Point = [x, y, 1.35]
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

/** A truck on main, and where its bed's middle is. */
type Truck = { x: number; cargo: boolean }

function truck({ x, cargo }: Truck): Thing[] {
  const y = stopAt(STOP.truck)[1]
  const alpha = clamp(x + 1.2) * clamp(11.9 - x) // it fades at the island's edges
  const wheel = (wx: number) =>
    drawOn("left", [wx, y + 0.86, GROUND + 0.32], () => {
      circle([0, 0], 12, palette.tire)
      circle([0, 0], 5, "#fff")
    })
  const bed = () => {
    slab(x - 1.1, y - 0.8, x + 2.2, y + 1.05, GROUND, palette.curb, 0)
    box(x - 1, y - 0.86, 0.3, x + 1, y + 0.86, BELT, yellow)
    wheel(x - 0.5)
  }
  const cab = () => {
    box(x + 1.02, y - 0.86, 0.05, x + 2.2, y + 0.86, 1.65, metal)
    facingLeft(x + 1.3, x + 2, y + 0.86, 0.85, 1.42, palette.glass)
    facingRight(x + 2.2, y - 0.68, y + 0.68, 0.85, 1.42, palette.glass)
    wheel(x + 1.62)
  }
  // At the dock its parts are separate, so that a tray can slide on between them.
  if (!cargo && alpha === 1)
    return [
      { bounds: [x - 1, y - 0.86, GROUND, x + 1, y + 0.86, BELT], draw: bed },
      { bounds: [x + 1.02, y - 0.86, GROUND, x + 2.2, y + 0.86, 1.65], draw: cab },
    ]
  const draw = () => {
    bed()
    if (cargo) drawTray({ at: [x, y], z: BELT, alpha: 1, done: WORK.length })
    cab()
  }
  return [{ bounds: [x - 1, y - 0.86, GROUND, x + 2.2, y + 0.86, 1.65], draw: () => fade(alpha, draw) }]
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
  hands: Record<Person, Hand>
  arms: Record<Job, Arm>
  trucks: Truck[]
}

/** In front of a person. */
function reach(who: Person, aside: number, out: number, z: number): Point {
  return [...beside(who).at(aside, out), z]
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
const LATER = 0.17 // the second robot at a stop waits this long

/** Brings a page down onto the tray, then takes a new one. */
function writing(who: "intent" | "rules", t: number): Hand {
  const ready = reach(who, -0.1, 2.3, 1.75)
  const down = reach(who, 0, 2.95, 0.95)
  const side = reach(who, -0.3, 1.9, 0.95)
  return {
    at: keyframed(t, [[0, ready], [0.02, ready], [PLACED, down], [0.15, down], [0.23, ready], [0.32, side], [0.8, side], [0.97, ready], [1, ready]]),
    size: t < PLACED ? 1 : span(t, 0.82, 0.95),
    landed: t < PLACED ? span(t, 0.03, PLACED) : 0,
  }
}
/** Stamps the README of the tray that has just arrived. */
function stamping(t: number): Hand {
  const ready = reach("approve", 0.4, 2.2, 1.95)
  const side = reach("approve", 0.35, 1.95, 1.15)
  const above = reach("approve", 0.33, 3.2, 1.75)
  const down = reach("approve", 0.33, 3.33, BELT + 0.14 + 0.34)
  return {
    at: keyframed(t, [[0, ready], [0.05, ready], [0.2, side], [0.72, side], [0.8, ready], [0.87, above], [0.91, down], [0.93, down], [1, ready]]),
    size: 1,
    landed: 0,
  }
}
/** Lowers a part onto the tray, then takes the next one from the machine while the belt runs. */
function lifting(step: Job, time: number): Arm {
  const t = isSecond(step) ? (time - LATER + 1) % 1 : time
  const [x, y] = stopAt(STOP[step])
  const [rx, ry] = robotAt(step)
  const over = (z: number): Point => [x + SPOT[step][0], y + SPOT[step][1], z]
  const stock = (z: number): Point => [rx + 0.95, ry + STOCK, z]
  const [ready, down] = [2.3, BELT + 0.14 + HELD]
  return {
    hand: keyframed(t, [
      [0, over(ready)], [0.02, over(ready)], [PLACED, over(down)], [0.15, over(down)], [0.23, over(ready)],
      [0.27, over(ready)], [0.43, stock(ready)], [0.51, stock(BENCH + HELD)], [0.53, stock(BENCH + HELD)],
      [0.6, stock(ready)], [0.8, over(ready)], [1, over(ready)],
    ]),
    holding: t >= TAKEN,
    taken: t >= TAKEN,
    refilled: span(t, 0.62, 0.76),
    blink: span(t, 0.3, 0.315) - span(t, 0.325, 0.34),
  }
}
/** One truck leaves along main with a finished tray, then the next one pulls in. */
function trucks(t: number): Truck[] {
  const [dock] = stopAt(STOP.truck)
  const gone = clamp((t - 0.02) / 0.34)
  if (gone < 1) return [{ x: dock + 9 * gone ** 1.8, cargo: true }]
  const here = clamp((t - 0.36) / 0.24)
  return [{ x: mix(-1.2, dock, 1 - (1 - here) ** 2), cargo: false }]
}

function momentAt(time: number): Moment {
  const t = (time / PERIOD) % 1
  const move = span(t, MOVE[0], MOVE[1])
  const arms = {
    ingest: lifting("ingest", t),
    profile: lifting("profile", t),
    transform: lifting("transform", t),
    export: lifting("export", t),
  }
  const trays = Array.from({ length: STOP.truck }, (_, stop): Tray => {
    const tray: Tray = { at: along((stop + move) * STEP), z: BELT, alpha: 1, done: 0, adding: {} }
    for (const work of WORK) {
      if (STOP[work] > stop) break
      const since = work in arms && isSecond(work as Job) ? t - LATER : t
      // The one at the last person got its check mark at the end of the loop before.
      if (STOP[work] < stop || work === "approve") tray.done++
      else if (since >= PLACED) tray.done += Math.max(0.01, span(since, PLACED, 0.22))
      else if (work in arms) tray.adding![work as Job] = arms[work as Job].hand[2] - HELD
    }
    return tray
  })
  trays[STOP.approve - 1].done += span(t, STAMPED, 0.98)
  // A new, empty tray drops in once the first has moved on.
  if (t > 0.74)
    trays.push({ at: stopAt(0), z: BELT + (1 - span(t, 0.74, 0.91)) * 1.1, alpha: span(t, 0.74, 0.82), done: 0 })
  return {
    travelled: move * STEP,
    trays,
    hands: { intent: writing("intent", t), rules: writing("rules", t), approve: stamping(t) },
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
    ...(["intent", "rules", "approve"] as const).flatMap((who) => [person(who), reaching(who, hands[who])]),
    ...(Object.keys(jobs) as Job[]).flatMap((step) => [bench(step, arms[step]), ...robotThings(step, arms[step])]),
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
