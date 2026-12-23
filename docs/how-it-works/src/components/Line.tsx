import { useEffect, useRef } from 'react'
import { fit, headlineEnd, inks, noise, smooth } from './noise'

/** The autoMETA line, drawn once: noise from the left that goes quiet where the headline above it ends. */
export function Line({ seed = 0 }: { seed?: number }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current!
    const ink = inks(canvas)
    const draw = () => {
      const { cx, w, h } = fit(canvas)
      const end = headlineEnd(canvas.closest('header')?.querySelector('h1'))
      const gate = Math.max(60, Math.min(end === null ? w * 0.45 : end - canvas.getBoundingClientRect().left + 10, w - 40))
      const mid = h / 2
      const calm = 110
      cx.clearRect(0, 0, w, h)
      const fade = cx.createLinearGradient(Math.max(gate - calm, 0), 0, gate, 0)
      fade.addColorStop(0, ink.noise)
      fade.addColorStop(1, ink.brass)
      cx.strokeStyle = fade
      cx.lineWidth = 1.6
      cx.beginPath()
      for (let x = 0; x <= gate; x += 2) {
        const y = mid + noise(x - seed * 613) * h * 0.3 * smooth((gate - x) / calm)
        if (x) cx.lineTo(x, y)
        else cx.moveTo(x, y)
      }
      cx.stroke()
      cx.strokeStyle = ink.brass
      cx.lineWidth = 2
      cx.beginPath()
      cx.moveTo(gate, mid)
      for (let x = gate + 116; x < w + 132; x += 132) {
        cx.lineTo(x - 9, mid)
        cx.lineTo(x, mid - 9)
        cx.lineTo(x + 9, mid)
      }
      cx.lineTo(w, mid)
      cx.moveTo(gate, mid - 15)
      cx.lineTo(gate, mid + 15)
      cx.stroke()
    }
    draw()
    const sized = new ResizeObserver(draw)
    sized.observe(canvas)
    document.fonts.ready.then(draw)
    return () => sized.disconnect()
  }, [seed])
  return <canvas ref={ref} className="rule" aria-hidden="true" />
}
