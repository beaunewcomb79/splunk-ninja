/**
 * Ninja Hero — uses the claymation ninja PNG from assets.
 * Served via Splunk Web static path (CSP-safe, same origin).
 */

interface NinjaHeroProps {
  className?: string
  size?: number
}

export function NinjaHero({ className = '', size = 120 }: NinjaHeroProps) {
  return (
    <img
      src="/static/app/Splunk_Ninja/images/ninja-hero.png"
      alt="Ninja assistant"
      width={size}
      height={size}
      className={`object-contain ${className}`}
      style={{ maxWidth: size, maxHeight: size }}
    />
  )
}
