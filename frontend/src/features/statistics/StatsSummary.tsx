import { BellRing, TriangleAlert, Timer, WifiOff } from 'lucide-react'
import type { Stats } from '../../api/client'
import { duration, degradedPercent } from '../../lib/statistics'

export function StatsSummary({ stats }: { stats: Stats }) {
  const cards = [
    {
      label: 'Disparos',
      value: stats.triggers,
      detail: 'Incidentes abertos no período',
      icon: BellRing,
    },
    {
      label: 'Disparos degradados',
      value: degradedPercent(stats.degraded_ratio),
      detail: `${stats.degraded_triggers} ${stats.degraded_triggers === 1 ? 'disparo degradado' : 'disparos degradados'}`,
      icon: TriangleAlert,
    },
    {
      label: 'Tempo degradado',
      value: duration(stats.degraded_s),
      detail: 'Tempo da central, em todas as zonas',
      icon: Timer,
    },
    {
      label: 'Tempo offline',
      value: duration(stats.offline_s),
      detail: 'Independe de zona e de testes',
      icon: WifiOff,
    },
  ]
  return (
    <section
      aria-label="Resumo das estatísticas"
      className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
    >
      {cards.map(({ label, value, detail, icon: Icon }) => (
        <article key={label} className="panel min-w-0 space-y-3">
          <h2 className="flex items-center gap-2 text-sm text-muted-foreground">
            <Icon size={18} aria-hidden="true" />
            {label}
          </h2>
          <p className="text-3xl font-semibold tabular-nums">{value}</p>
          <p className="text-xs text-muted-foreground">{detail}</p>
        </article>
      ))}
    </section>
  )
}
