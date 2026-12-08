export function CompassMark({
  className = '',
  decorative = false,
}: {
  className?: string;
  decorative?: boolean;
}) {
  return (
    <img
      className={className}
      src="/images/haritanka-mark.png"
      alt={decorative ? '' : 'Haritanka logosu'}
      aria-hidden={decorative || undefined}
      width={292}
      height={281}
    />
  );
}

export function Brand() {
  return (
    <span className="brand">
      <CompassMark className="brand__mark" decorative />
      <span className="brand__text">
        <img className="brand__wordmark" src="/images/haritanka-wordmark.png" alt="Haritanka" width={357} height={55} />
      </span>
    </span>
  );
}
