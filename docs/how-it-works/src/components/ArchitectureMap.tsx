import { useEffect, useRef, useState } from 'react'
import { MAP_HEIGHT, NODES, WIRES, type MapNode, type NodeId, type WireId } from '../data/architecture'
import { Glyph, icon, isGlyph } from './Glyph'

const ZONES = [
  { id: 'splunk', name: 'Splunk search head', x: 0, w: 340 },
  { id: 'gateway', name: 'Agent gateway', x: 460, w: 320 },
  { id: 'claude', name: 'Claude, by Anthropic', x: 890, w: 286 },
] as const

function Mark({ n }: { n: MapNode }) {
  return isGlyph(n.icon) ? <Glyph name={n.icon} size={32} /> : <img src={icon(n.icon)} alt="" />
}

const state = (all: boolean, on: boolean) => (all ? undefined : on)

/** `all` lights the whole map for the still version. */
type Props = { nodes?: NodeId[]; wires?: WireId[]; doing?: Partial<Record<NodeId, string>>; all?: boolean }

export function ArchitectureMap({ nodes = [], wires = [], doing = {}, all = false }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(1)
  useEffect(() => {
    const el = box.current!
    const measure = () => setScale(Math.min(1, el.clientWidth / 1176))
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  return (
    <>
      <div ref={box} className={all ? '' : 'max-[1000px]:hidden'} style={{ height: MAP_HEIGHT * scale }}>
        <div className="map" style={{ transform: `scale(${scale})`, transformOrigin: '0 0' }}>
          {ZONES.map((z) => (
            <div key={z.id} className="zone" style={{ left: z.x, width: z.w }}>
              <h3 className="px-[18px] pt-[18px] text-[20px]">{z.name}</h3>
            </div>
          ))}
          <div className="absolute" style={{ left: 908, top: 66, width: 250 }}>
            <img src={icon('claude-icon')} alt="" width="56" height="56" />
            <p className="mt-4 text-[15px] leading-[1.45] text-muted">Claude decides what to do next. The gateway does the reaching into Splunk, with tools you can see.</p>
          </div>
          <svg className="absolute inset-0" width="1176" height={MAP_HEIGHT} viewBox={`0 0 1176 ${MAP_HEIGHT}`} aria-hidden="true">
            <defs>
              <marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="4.5" markerHeight="4.5" orient="auto-start-reverse"><path d="M0 0 8 4 0 8z" fill="var(--am-accent)" /></marker>
              <marker id="tip-off" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 8 4 0 8z" fill="var(--am-edge)" /></marker>
            </defs>
            {(Object.keys(WIRES) as WireId[]).sort((a, b) => Number(wires.includes(a)) - Number(wires.includes(b))).map((id) => {
              const on = all || wires.includes(id)
              const w = WIRES[id]
              const tip = on ? 'url(#tip)' : 'url(#tip-off)'
              return (
                <g key={id}>
                  <path className="wire" data-on={on} d={w.d} markerStart={w.both ? tip : undefined} markerEnd={id === 'ml' ? undefined : tip} />
                  {on && !all && <path className="wire-run" d={w.d} pathLength={100} />}
                  {w.label && <text x={w.label.x} y={w.label.y} textAnchor="middle" fontSize="13.5" fontWeight="600" fill={on ? 'var(--am-text)' : 'var(--am-muted)'}>{w.label.text}</text>}
                </g>
              )
            })}
          </svg>
          {NODES.map((n) => (
            <div key={n.id} className="node" data-on={state(all, nodes.includes(n.id))} style={{ left: n.x, top: n.y, width: n.w, height: n.h }}>
              <Mark n={n} />
              <span><b>{n.name}</b><small data-doing={!!doing[n.id]}>{doing[n.id] ?? n.tech}</small></span>
            </div>
          ))}
        </div>
      </div>
      {!all && (
        <div className="grid gap-3 min-[1001px]:hidden">
          {ZONES.map((z) => (
            <section key={z.id} className="rounded-[22px] bg-well p-3 pt-5">
              <h3 className="px-3 text-[19px]">{z.name}</h3>
              <div className="mt-3 grid gap-1 min-[640px]:grid-cols-2">
                {NODES.filter((n) => n.zone === z.id).map((n) => (
                  <div key={n.id} className="node !static min-h-16 py-2" data-on={nodes.includes(n.id)}>
                    <Mark n={n} />
                    <span><b>{n.name}</b><small data-doing={!!doing[n.id]}>{doing[n.id] ?? n.tech}</small></span>
                  </div>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  )
}
