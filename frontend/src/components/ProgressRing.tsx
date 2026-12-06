interface ProgressRingProps {
  percent: number;
  size?: number;
  stroke?: number;
  color?: string;
  trackColor?: string;
  label?: string;
  sublabel?: string;
  className?: string;
}

export function ProgressRing({
  percent,
  size = 96,
  stroke = 9,
  color = 'var(--color-teal)',
  trackColor = 'rgba(23, 50, 77, 0.12)',
  label,
  sublabel,
  className = '',
}: ProgressRingProps) {
  const safePercent = Math.max(0, Math.min(100, Math.round(percent)));
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const dash = (safePercent / 100) * circumference;

  return (
    <div
      className={`progress-ring ${className}`.trim()}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`${label ?? 'İlerleme'}: yüzde ${safePercent}`}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={trackColor}
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${dash} ${circumference - dash}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <span className="progress-ring__content">
        <strong>{label ?? `${safePercent}%`}</strong>
        {sublabel ? <span>{sublabel}</span> : null}
      </span>
    </div>
  );
}
