import { useEffect, useRef } from 'react'
import { fit, inks, noise, smooth } from './noise'

const LAST = 3

/** A mistake comes in as noise and leaves as a rule. `to` is the station it should reach. */
export function LessonLine({ run, onStep }: { run: number; onStep: (i: number) => void }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const cv = ref.current!
    const ink = inks(cv)
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let at = run === 0 || still ? LAST : -1
    let t = 0
    const paint = () => {
      const { cx, w, h } = fit(cv)
      // Each stop sits over its own column of text below: four columns, 28px apart.
      const xs = [0, 1, 2, 3].map((i) => ((w + 28) / 4) * i + 9)
      const mid = h - 38
      const top = 16
      const right = w - 10
      const i = Math.max(0, Math.min(LAST, Math.floor(at)))
      const x = at < 0 ? xs[0] - 90 * -at : i >= LAST ? xs[LAST] : xs[i] + (xs[i + 1] - xs[i]) * (at - i)
      const size = at >= LAST ? 0 : 26 * (1 - Math.max(at, 0) / LAST) ** 0.75 + 4
      const half = 62
      cx.clearRect(0, 0, w, h)
      cx.lineWidth = 2
      cx.strokeStyle = ink.brass
      cx.beginPath(); cx.moveTo(8, mid); cx.lineTo(Math.max(8, at >= LAST ? right - 18 : x - half), mid); cx.stroke()
      if (at < LAST) {
        cx.lineWidth = 1.5; cx.strokeStyle = ink.edge
        cx.beginPath(); cx.moveTo(Math.min(right - 18, x + half), mid); cx.lineTo(right - 18, mid); cx.stroke()
        cx.lineWidth = 1.8; cx.strokeStyle = ink.alert
        cx.beginPath()
        const from = Math.max(0, x - half)
        for (let px = from; px <= Math.min(w, x + half); px += 2) {
          const y = mid + noise(px * 1.6 - t * 150) * size * smooth(1 - Math.abs(px - x) / half)
          if (px === from) cx.moveTo(px, y); else cx.lineTo(px, y)
        }
        cx.stroke()
      }
      // The way back: what was learned goes into the start of the next build.
      const done = at >= LAST
      cx.strokeStyle = done ? ink.brass : ink.edge
      cx.fillStyle = cx.strokeStyle
      cx.lineWidth = done ? 2 : 1.5
      cx.beginPath()
      cx.moveTo(right - 18, mid)
      cx.arcTo(right, mid, right, mid - 18, 18)
      cx.arcTo(right, top, right - 18, top, 18)
      cx.arcTo(xs[0], top, xs[0], top + 18, 18)
      cx.lineTo(xs[0], mid - 18)
      cx.stroke()
      cx.beginPath(); cx.moveTo(xs[0] - 6, mid - 20); cx.lineTo(xs[0] + 6, mid - 20); cx.lineTo(xs[0], mid - 9); cx.fill()
      const words = w > 620 ? 'The next build starts with the lesson already in hand' : 'Into the next build'
      cx.font = `600 15px ${ink.font}`
      cx.textAlign = 'center'
      cx.textBaseline = 'middle'
      const tw = cx.measureText(words).width + 28
      cx.clearRect(w / 2 - tw / 2, 0, tw, 32)
      cx.fillStyle = done ? ink.text : ink.muted
      cx.fillText(words, w / 2, top)
      xs.forEach((sx, k) => {
        cx.beginPath(); cx.arc(sx, mid, 6, 0, Math.PI * 2)
        cx.fillStyle = at >= k ? ink.brass : '#1d2329'; cx.fill()
        cx.lineWidth = 2; cx.strokeStyle = at >= k ? ink.brass : ink.edge; cx.stroke()
      })
    }
    let raf = 0
    let t0 = 0
    let shown = -1
    const frame = (now: number) => {
      if (!t0) t0 = now
      t = (now - t0) / 1000
      const leg = Math.max(0, t - 0.5) / 2.1
      const k = Math.floor(leg)
      at = t < 0.5 ? t / 0.5 - 1 : Math.min(LAST, k + smooth(((leg - k) * 2.1 - 1.5) / 0.6))
      const here = Math.max(0, Math.min(LAST, Math.round(at)))
      if (here !== shown) { shown = here; onStep(here) }
      paint()
      if (at < LAST) raf = requestAnimationFrame(frame)
    }
    if (at === LAST) { onStep(LAST); paint() } else raf = requestAnimationFrame(frame)
    const ro = new ResizeObserver(paint)
    document.fonts.ready.then(paint)
    ro.observe(cv)
    return () => { cancelAnimationFrame(raf); ro.disconnect() }
  }, [run, onStep])
  return <canvas ref={ref} className="block h-[150px] w-full" aria-hidden="true" />
}
