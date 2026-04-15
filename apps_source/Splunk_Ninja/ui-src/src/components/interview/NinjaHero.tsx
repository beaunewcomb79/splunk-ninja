/**
 * Ninja Hero — inline SVG illustration for the interview overlay.
 * Renders a stylized ninja character in the ocean blue palette.
 * Uses currentColor and CSS custom properties for theme integration.
 *
 * INT-11: Ninja hero displayed in upper left of interview overlay.
 * INT-12: Inline SVG — no external image requests (Splunk CSP safe).
 */

interface NinjaHeroProps {
  className?: string
  size?: number
}

export function NinjaHero({ className = '', size = 120 }: NinjaHeroProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label="Ninja assistant"
    >
      {/* Subtle glow behind the ninja */}
      <defs>
        <radialGradient id="ninja-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="var(--color-link-blue, #2E7DA8)" stopOpacity="0.3" />
          <stop offset="100%" stopColor="var(--color-link-blue, #2E7DA8)" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="ninja-body" x1="60" y1="35" x2="60" y2="110" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#1a2a3a" />
          <stop offset="100%" stopColor="#0f1a24" />
        </linearGradient>
        <linearGradient id="ninja-mask" x1="40" y1="38" x2="80" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#2E7DA8" />
          <stop offset="100%" stopColor="#1D5A7A" />
        </linearGradient>
      </defs>

      {/* Background glow */}
      <circle cx="60" cy="60" r="55" fill="url(#ninja-glow)" />

      {/* Body — hooded cloak shape */}
      <path
        d="M60 30 C40 30, 25 50, 25 70 C25 90, 35 105, 60 110 C85 105, 95 90, 95 70 C95 50, 80 30, 60 30Z"
        fill="url(#ninja-body)"
        stroke="#2E7DA8"
        strokeWidth="1.5"
        strokeOpacity="0.4"
      />

      {/* Hood peak */}
      <path
        d="M60 18 C52 18, 40 25, 38 35 L60 28 L82 35 C80 25, 68 18, 60 18Z"
        fill="#0f1a24"
        stroke="#2E7DA8"
        strokeWidth="1"
        strokeOpacity="0.3"
      />

      {/* Mask band across eyes */}
      <path
        d="M35 38 C35 34, 40 30, 60 30 C80 30, 85 34, 85 38 C85 44, 80 48, 60 48 C40 48, 35 44, 35 38Z"
        fill="url(#ninja-mask)"
        opacity="0.9"
      />

      {/* Eyes — glowing dots */}
      <ellipse cx="48" cy="39" rx="4" ry="3.5" fill="#e0f0ff" opacity="0.95" />
      <ellipse cx="72" cy="39" rx="4" ry="3.5" fill="#e0f0ff" opacity="0.95" />

      {/* Eye pupils */}
      <circle cx="49" cy="39" r="1.8" fill="#0a1520" />
      <circle cx="73" cy="39" r="1.8" fill="#0a1520" />

      {/* Eye glint */}
      <circle cx="50.5" cy="37.5" r="0.8" fill="#ffffff" opacity="0.8" />
      <circle cx="74.5" cy="37.5" r="0.8" fill="#ffffff" opacity="0.8" />

      {/* Mask tail flowing to the right */}
      <path
        d="M85 36 C90 34, 100 36, 105 32 C102 38, 95 40, 85 40Z"
        fill="url(#ninja-mask)"
        opacity="0.7"
      />
      <path
        d="M85 39 C92 38, 98 42, 102 38 C100 44, 93 44, 85 42Z"
        fill="url(#ninja-mask)"
        opacity="0.5"
      />

      {/* Arms crossed pose — stylized */}
      <path
        d="M38 65 C32 60, 28 70, 35 75 L50 70 Z"
        fill="#0f1a24"
        stroke="#2E7DA8"
        strokeWidth="0.8"
        strokeOpacity="0.3"
      />
      <path
        d="M82 65 C88 60, 92 70, 85 75 L70 70 Z"
        fill="#0f1a24"
        stroke="#2E7DA8"
        strokeWidth="0.8"
        strokeOpacity="0.3"
      />

      {/* Belt / sash */}
      <path
        d="M40 72 C45 70, 55 69, 60 69 C65 69, 75 70, 80 72 C78 74, 65 75, 60 75 C55 75, 42 74, 40 72Z"
        fill="#2E7DA8"
        opacity="0.6"
      />

      {/* Shuriken on belt — small star */}
      <polygon
        points="60,70 61.5,72 64,72 62,73.5 63,76 60,74.5 57,76 58,73.5 56,72 58.5,72"
        fill="#62929E"
        opacity="0.8"
      />
    </svg>
  )
}
