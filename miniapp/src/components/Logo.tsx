export default function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 256 256" xmlns="http://www.w3.org/2000/svg">
      <mask id="es-bubble">
        <path
          fill="#fff"
          d="M128 22C70 22 24 67 24 123c0 33 15 62 39 80-5 17-15 29-26 36 20 3 41-3 57-15 11 4 22 6 34 6 58 0 104-45 104-108S186 22 128 22Z"
        />
        <rect x="150" y="86" width="110" height="27" rx="13.5" fill="#000" />
        <rect x="150" y="137" width="110" height="27" rx="13.5" fill="#000" />
      </mask>
      <rect width="256" height="256" fill="var(--accent)" mask="url(#es-bubble)" />
      <rect x="64" y="110" width="15" height="34" rx="7.5" fill="var(--surface)" />
      <rect x="92" y="78" width="15" height="98" rx="7.5" fill="var(--surface)" />
      <rect x="120" y="98" width="15" height="58" rx="7.5" fill="var(--surface)" />
    </svg>
  )
}
