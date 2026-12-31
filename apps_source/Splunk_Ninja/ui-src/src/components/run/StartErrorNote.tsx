import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useRunStore } from '@/stores/runStore'

/** Why the last start did not happen, with a way to the run that was in the way. */
export function StartErrorNote() {
  const error = useRunStore((s) => s.startError)
  const follow = useRunStore((s) => s.follow)
  const navigate = useNavigate()
  const ref = useRef<HTMLParagraphElement>(null)

  // The start button of a long form is far from here.
  useEffect(() => {
    if (error) ref.current?.scrollIntoView({ block: 'center' })
  }, [error])

  if (!error) return null
  const { message, blockedBy } = error

  return (
    <p ref={ref} role="alert" className="text-[14px] text-amber-300">
      {message}
      {blockedBy && (
        <button
          type="button"
          onClick={() => {
            follow(blockedBy.run_id, blockedBy)
            navigate('/dashboards')
          }}
          className="ml-[10px] text-[var(--color-link-blue)] hover:underline"
        >
          Show the running build
        </button>
      )}
    </p>
  )
}
