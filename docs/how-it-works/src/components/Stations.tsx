/** Named stops on a line. Everything behind the current one is done, so it is brass. */
export function Stations({ names, at, onPick, label }: { names: string[]; at: number; onPick: (i: number) => void; label: string }) {
  return (
    <ol className="stations" aria-label={label}>
      {names.map((name, i) => (
        <li key={name}>
          <button type="button" data-state={i < at ? 'past' : i === at ? 'now' : 'next'} aria-current={i === at ? 'step' : undefined} onClick={() => onPick(i)}>
            <i />
            <span>{name}</span>
          </button>
        </li>
      ))}
    </ol>
  )
}
