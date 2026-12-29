export interface ProgressBarProps {
  value: number
  max: number
  label: string
  className?: string
  /** "lesson": the chunky green bar at the top of a lesson. */
  tone?: 'saffron' | 'lesson'
}

export function ProgressBar({ value, max, label, className = '', tone = 'saffron' }: ProgressBarProps) {
  const safeMax = Math.max(1, max)
  const percent = Math.min(100, Math.max(0, (value / safeMax) * 100))
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={safeMax}
      aria-valuenow={Math.min(value, safeMax)}
      className={`w-full overflow-hidden rounded-full bg-cream-200 ${
        tone === 'lesson' ? 'h-4' : 'h-3'
      } ${className}`}
    >
      <div
        className={`relative h-full rounded-full transition-all duration-500 ${
          tone === 'lesson' ? 'bg-leaf-500' : 'bg-saffron-500'
        }`}
        style={{ width: `${percent}%` }}
      >
        {/* A soft highlight makes the bar read as a rounded, physical tube. */}
        <span
          aria-hidden="true"
          className="absolute inset-x-2 top-1 h-1 rounded-full bg-white/40"
        />
      </div>
    </div>
  )
}
