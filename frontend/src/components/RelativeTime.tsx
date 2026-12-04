import { useEffect, useState } from 'react'
import { dateTime, relativeTime } from '../lib/format'
export function RelativeTime({ value }: { value: string | null }) {
  const [, tick] = useState(0)
  useEffect(() => {
    const timer = window.setInterval(() => tick((value) => value + 1), 15_000)
    return () => window.clearInterval(timer)
  }, [])
  return (
    <time dateTime={value ?? undefined} title={dateTime(value)} className="tabular-nums">
      {relativeTime(value)}
    </time>
  )
}
