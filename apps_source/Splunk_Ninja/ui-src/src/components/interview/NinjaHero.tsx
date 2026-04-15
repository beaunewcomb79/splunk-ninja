/**
 * Ninja Hero — claymation-style inline SVG ninja character.
 * Chunky, rounded, playful proportions like a Pixar/clay figure.
 * Ocean blue palette. CSP-safe inline SVG.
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
      viewBox="0 0 200 200"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label="Ninja assistant"
    >
      <defs>
        {/* Claymation highlight — top-lit sphere effect */}
        <radialGradient id="clay-body" cx="45%" cy="35%" r="55%">
          <stop offset="0%" stopColor="#2a3d4f" />
          <stop offset="60%" stopColor="#1a2a3a" />
          <stop offset="100%" stopColor="#0f1a24" />
        </radialGradient>
        <radialGradient id="clay-head" cx="45%" cy="30%" r="55%">
          <stop offset="0%" stopColor="#2a3d4f" />
          <stop offset="70%" stopColor="#1a2a3a" />
          <stop offset="100%" stopColor="#0f1a24" />
        </radialGradient>
        <radialGradient id="clay-mask" cx="40%" cy="35%" r="60%">
          <stop offset="0%" stopColor="#45a0cc" />
          <stop offset="100%" stopColor="#2E7DA8" />
        </radialGradient>
        <radialGradient id="clay-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#2E7DA8" stopOpacity="0.25" />
          <stop offset="100%" stopColor="#2E7DA8" stopOpacity="0" />
        </radialGradient>
        {/* Soft shadow under character */}
        <radialGradient id="clay-shadow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#000" stopOpacity="0.3" />
          <stop offset="100%" stopColor="#000" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* Ambient glow */}
      <circle cx="100" cy="95" r="85" fill="url(#clay-glow)" />

      {/* Ground shadow — claymation always has a contact shadow */}
      <ellipse cx="100" cy="178" rx="42" ry="8" fill="url(#clay-shadow)" />

      {/* Body — chunky rounded rectangle, clay proportions */}
      <rect x="55" y="90" width="90" height="80" rx="30" ry="30" fill="url(#clay-body)" />
      {/* Body highlight — top rim light */}
      <ellipse cx="85" cy="98" rx="28" ry="6" fill="#2a3d4f" opacity="0.5" />

      {/* Head — oversized sphere (claymation big-head proportions) */}
      <circle cx="100" cy="62" r="42" fill="url(#clay-head)" />
      {/* Head highlight — clay specular */}
      <ellipse cx="88" cy="45" rx="18" ry="10" fill="#2a3d4f" opacity="0.4" />

      {/* Mask band — wraps around the head like a thick clay strip */}
      <path
        d="M58 55 C58 42, 72 32, 100 32 C128 32, 142 42, 142 55 C142 70, 128 78, 100 78 C72 78, 58 70, 58 55Z"
        fill="url(#clay-mask)"
      />
      {/* Mask clay highlight */}
      <ellipse cx="90" cy="44" rx="22" ry="8" fill="#5ab8e0" opacity="0.3" />

      {/* Eyes — big, round, expressive (claymation oversized eyes) */}
      <ellipse cx="82" cy="57" rx="10" ry="11" fill="#e8f4ff" />
      <ellipse cx="118" cy="57" rx="10" ry="11" fill="#e8f4ff" />
      {/* Pupils — large, friendly */}
      <circle cx="85" cy="58" r="5.5" fill="#0a1520" />
      <circle cx="121" cy="58" r="5.5" fill="#0a1520" />
      {/* Eye glints — clay-style double highlight */}
      <circle cx="87" cy="54" r="2.5" fill="#ffffff" opacity="0.9" />
      <circle cx="123" cy="54" r="2.5" fill="#ffffff" opacity="0.9" />
      <circle cx="83" cy="60" r="1.2" fill="#ffffff" opacity="0.5" />
      <circle cx="119" cy="60" r="1.2" fill="#ffffff" opacity="0.5" />

      {/* Mask tail — thick, flowing ribbon (claymation weight) */}
      <path
        d="M142 50 C152 46, 165 50, 172 42 C170 52, 160 56, 148 54 C155 58, 168 62, 175 55 C172 66, 158 64, 148 58Z"
        fill="url(#clay-mask)"
        opacity="0.85"
      />

      {/* Arms — stubby, rounded (claymation proportions) */}
      {/* Left arm — resting on hip */}
      <path
        d="M58 108 C42 102, 32 115, 40 128 C44 134, 52 130, 55 124 L58 115Z"
        fill="url(#clay-body)"
      />
      {/* Left hand — chunky ball */}
      <circle cx="42" cy="126" r="8" fill="url(#clay-head)" />

      {/* Right arm — raised in a wave/greeting */}
      <path
        d="M142 108 C155 98, 168 95, 168 108 C168 115, 160 120, 152 118 L145 112Z"
        fill="url(#clay-body)"
      />
      {/* Right hand — waving */}
      <circle cx="166" cy="104" r="9" fill="url(#clay-head)" />
      {/* Wave motion lines */}
      <path d="M178 96 C182 92, 186 94, 184 98" stroke="#2E7DA8" strokeWidth="2" strokeLinecap="round" opacity="0.5" />
      <path d="M180 102 C185 100, 188 103, 185 106" stroke="#2E7DA8" strokeWidth="1.5" strokeLinecap="round" opacity="0.4" />

      {/* Belt / sash — thick clay strip */}
      <path
        d="M60 130 C70 126, 90 124, 100 124 C110 124, 130 126, 140 130 C138 136, 115 138, 100 138 C85 138, 62 136, 60 130Z"
        fill="#2E7DA8"
        opacity="0.7"
      />
      {/* Belt highlight */}
      <ellipse cx="95" cy="128" rx="20" ry="3" fill="#45a0cc" opacity="0.3" />

      {/* Shuriken on belt — chunky star */}
      <polygon
        points="100,126 103,130 108,130 104,134 106,139 100,136 94,139 96,134 92,130 97,130"
        fill="#62929E"
      />
      {/* Shuriken highlight */}
      <circle cx="100" cy="132" r="2" fill="#8cc4c4" opacity="0.5" />

      {/* Feet — chunky rounded stubs poking out bottom */}
      <ellipse cx="78" cy="170" rx="14" ry="8" fill="url(#clay-head)" />
      <ellipse cx="122" cy="170" rx="14" ry="8" fill="url(#clay-head)" />
      {/* Foot highlights */}
      <ellipse cx="76" cy="167" rx="6" ry="3" fill="#2a3d4f" opacity="0.3" />
      <ellipse cx="120" cy="167" rx="6" ry="3" fill="#2a3d4f" opacity="0.3" />
    </svg>
  )
}
