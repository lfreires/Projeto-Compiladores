import type { Presentation } from '../lib/domain'

export function StatusBadge({ status }: { status: Presentation }) {
  const Icon = status.icon
  return (
    <span className={`badge tone-${status.tone}`}>
      <Icon
        aria-hidden="true"
        size={15}
        className={status.pulse ? 'motion-safe:animate-pulse' : ''}
      />
      {status.label}
    </span>
  )
}
