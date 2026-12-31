import { useCallback, useEffect, useState } from 'react'

/**
 * Steps forward on a timer once Play is pressed, and stops at the last step or when someone picks one.
 * The first Play always starts from the beginning, even when the page opens on a later step.
 */
export function usePlayer(count: number, ms: number, start = 0) {
  const [at, setAt] = useState(start)
  const [playing, setPlaying] = useState(false)
  const [touched, setTouched] = useState(false)
  useEffect(() => {
    if (!playing) return
    if (at >= count - 1) {
      setPlaying(false)
      return
    }
    const t = setTimeout(() => setAt(at + 1), ms)
    return () => clearTimeout(t)
  }, [playing, at, count, ms])
  const pick = useCallback((i: number) => { setPlaying(false); setTouched(true); setAt(i) }, [])
  const toggle = useCallback(() => {
    if (playing) return setPlaying(false)
    setAt((a) => (a >= count - 1 || !touched ? 0 : a))
    setTouched(true)
    setPlaying(true)
  }, [playing, count, touched])
  return { at, playing, pick, toggle }
}
