import { useCallback, useEffect, useState } from 'react'

/** Steps forward on a timer once Play is pressed, and stops at the last step or when someone picks one. */
export function usePlayer(count: number, ms: number) {
  const [at, setAt] = useState(0)
  const [playing, setPlaying] = useState(false)
  useEffect(() => {
    if (!playing) return
    if (at >= count - 1) {
      setPlaying(false)
      return
    }
    const t = setTimeout(() => setAt(at + 1), ms)
    return () => clearTimeout(t)
  }, [playing, at, count, ms])
  const pick = useCallback((i: number) => { setPlaying(false); setAt(i) }, [])
  const toggle = useCallback(() => {
    if (playing) return setPlaying(false)
    setAt((a) => (a >= count - 1 ? 0 : a))
    setPlaying(true)
  }, [playing, count])
  return { at, playing, pick, toggle }
}
