export default function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 256 256" xmlns="http://www.w3.org/2000/svg">
      <mask id="es-bubble">
        <path
          fill="#fff"
          d="M128 22C70 22 24 67 24 123c0 33 15 62 39 80-5 17-15 29-26 36 20 3 41-3 57-15 11 4 22 6 34 6 58 0 104-45 104-108S186 22 128 22Z"
        />
        <rect x="146" y="80" width="120" height="28" rx="14" fill="#000" />
        <rect x="146" y="148" width="120" height="28" rx="14" fill="#000" />
        <rect x="60" y="106" width="18" height="40" rx="9" fill="#000" />
        <rect x="88" y="74" width="18" height="104" rx="9" fill="#000" />
        <rect x="116" y="94" width="18" height="64" rx="9" fill="#000" />
      </mask>
      <rect width="256" height="256" fill="var(--accent)" mask="url(#es-bubble)" />
    </svg>
  )
}
