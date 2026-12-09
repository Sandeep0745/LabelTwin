// Keeps the marks on a moving label. An answer from the server belongs to a picture that is about a
// third of a second old; four pieces of that picture are found again in the newest camera picture,
// and the marks are moved with them. Only the drawing moves: it never changes a verdict.
import type { Quad } from '../api/liveScan'

export const SMALL = 200 // width of the pictures that are compared

export interface Small { data: Float32Array; w: number; h: number }

export function shrink(v: HTMLVideoElement, canvas: HTMLCanvasElement): Small | null {
  if (!v.videoWidth) return null
  const w = SMALL
  const h = Math.round((SMALL * v.videoHeight) / v.videoWidth)
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w
    canvas.height = h
  }
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return null
  ctx.drawImage(v, 0, 0, w, h)
  const rgba = ctx.getImageData(0, 0, w, h).data
  const data = new Float32Array(w * h)
  for (let i = 0; i < data.length; i++) data[i] = (rgba[i * 4] ?? 0) * 0.3 + (rgba[i * 4 + 1] ?? 0) * 0.59 + (rgba[i * 4 + 2] ?? 0) * 0.11
  return { data, w, h }
}

type Move = [number, number]

/** Mean difference between a piece of `a` and the same piece of `b`, moved by (dx, dy). */
function difference(a: Small, b: Small, x0: number, y0: number, x1: number, y1: number, dx: number, dy: number): number {
  let sum = 0
  let n = 0
  for (let y = y0; y < y1; y += 2) {
    const yy = y + dy
    if (yy < 0 || yy >= b.h) continue
    for (let x = x0; x < x1; x += 2) {
      const xx = x + dx
      if (xx < 0 || xx >= b.w) continue
      sum += Math.abs((a.data[y * a.w + x] ?? 0) - (b.data[yy * b.w + xx] ?? 0))
      n++
    }
  }
  return n * 8 < (x1 - x0) * (y1 - y0) ? Infinity : sum / n
}

/** The lowest point between three neighbouring values, for a finer position than one pixel. */
const between = (l: number, m: number, r: number) => {
  const d = l - 2 * m + r
  return Number.isFinite(d) && d > 1e-6 ? Math.max(-0.5, Math.min(0.5, (l - r) / (2 * d))) : 0
}

export class Tracker {
  private moves: Move[] = []
  private readonly from: Small
  private readonly pieces: [number, number, number, number][] = []

  constructor(from: Small, outline: Quad, frameWidth: number, start: Move) {
    this.from = from
    const k = from.w / frameWidth
    const xs = outline.map((p) => p[0] * k)
    const ys = outline.map((p) => p[1] * k)
    const [x0, x1] = [Math.max(0, Math.min(...xs)), Math.min(from.w, Math.max(...xs))]
    const [y0, y1] = [Math.max(0, Math.min(...ys)), Math.min(from.h, Math.max(...ys))]
    for (const [a, b] of [[0.04, 0.02], [0.54, 0.02], [0.04, 0.5], [0.54, 0.5]] as const) {
      const at = [x0 + (x1 - x0) * a, y0 + (y1 - y0) * b, x0 + (x1 - x0) * (a + 0.42), y0 + (y1 - y0) * (b + 0.46)].map(Math.round)
      this.pieces.push(at as [number, number, number, number])
      this.moves.push([...start])
    }
  }

  /** How far the label has moved on average, in small pixels. */
  get drift(): Move {
    const n = this.moves.length || 1
    return [this.moves.reduce((s, m) => s + m[0], 0) / n, this.moves.reduce((s, m) => s + m[1], 0) / n]
  }

  /** SVG matrix from the old picture to `now`, in pixels of a picture `frameWidth` wide. */
  follow(now: Small, frameWidth: number, reach: number): string | null {
    if (now.w !== this.from.w || now.h !== this.from.h) return null
    const pairs: { x: number; y: number; u: number; v: number }[] = []
    this.pieces.forEach(([x0, y0, x1, y1], i) => {
      const [cx, cy] = (this.moves[i] ?? [0, 0]).map(Math.round) as Move
      const cost = (dx: number, dy: number) => difference(this.from, now, x0, y0, x1, y1, dx, dy)
      let best = [Infinity, cx, cy] as [number, number, number]
      for (let dy = cy - reach; dy <= cy + reach; dy++)
        for (let dx = cx - reach; dx <= cx + reach; dx++) {
          const c = cost(dx, dy)
          if (c < best[0]) best = [c, dx, dy]
        }
      const [c, dx, dy] = best
      if (!Number.isFinite(c)) return
      const fx = dx + between(cost(dx - 1, dy), c, cost(dx + 1, dy))
      const fy = dy + between(cost(dx, dy - 1), c, cost(dx, dy + 1))
      this.moves[i] = [fx, fy]
      const [x, y] = [(x0 + x1) / 2, (y0 + y1) / 2]
      pairs.push({ x, y, u: x + fx, v: y + fy })
    })
    if (pairs.length < 4) return null
    // Turn, size and shift together (no shear): steady with only four points.
    const mean = (f: (p: (typeof pairs)[0]) => number) => pairs.reduce((s, p) => s + f(p), 0) / pairs.length
    const [mx, my, mu, mv] = [mean((p) => p.x), mean((p) => p.y), mean((p) => p.u), mean((p) => p.v)]
    let [re, im, power] = [0, 0, 0]
    for (const p of pairs) {
      const [x, y, u, v] = [p.x - mx, p.y - my, p.u - mu, p.v - mv]
      re += x * u + y * v
      im += x * v - y * u
      power += x * x + y * y
    }
    if (power < 1) return null
    const [a, b] = [re / power, im / power]
    if (Math.abs(Math.hypot(a, b) - 1) > 0.25) return null
    const k = frameWidth / now.w
    return `matrix(${a} ${b} ${-b} ${a} ${(mu - a * mx + b * my) * k} ${(mv - b * mx - a * my) * k})`
  }
}
