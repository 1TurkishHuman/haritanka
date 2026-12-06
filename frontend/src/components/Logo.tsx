export function CompassMark({
  className = '',
  decorative = false,
}: {
  className?: string;
  decorative?: boolean;
}) {
  return (
    <svg
      className={className}
      viewBox="0 0 64 64"
      role={decorative ? undefined : 'img'}
      aria-label={decorative ? undefined : 'Harita Pusulası logosu'}
      aria-hidden={decorative || undefined}
    >
      <rect width="64" height="64" rx="18" fill="currentColor" opacity="0.12" />
      <circle cx="32" cy="32" r="21" fill="none" stroke="currentColor" strokeWidth="2.4" />
      <circle cx="32" cy="32" r="16" fill="none" stroke="currentColor" strokeWidth="1" opacity="0.5" />
      <path d="M32 12.5 39 32l-7 19.5L25 32l7-19.5Z" fill="var(--color-orange)" />
      <path d="M32 12.5 39 32l-7 7.2V12.5Z" fill="var(--color-coral)" />
      <path d="M32 51.5 25 32l7-7.2v26.7Z" fill="var(--color-teal)" />
      <circle cx="32" cy="32" r="3.6" fill="var(--color-navy)" />
    </svg>
  );
}

export function Brand() {
  return (
    <span className="brand">
      <CompassMark className="brand__mark" decorative />
      <span className="brand__text">
        <span className="brand__name">Harita Pusulası</span>
        <span className="brand__tagline">Keşfederek öğren</span>
      </span>
    </span>
  );
}
