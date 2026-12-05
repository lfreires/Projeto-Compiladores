import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from 'recharts'
import type { Stats } from '../../api/client'
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '../../components/ui/chart'
import { bucketLabel } from '../../lib/statistics'

const config = {
  triggers: { label: 'Todos os disparos', color: 'var(--primary)' },
  degraded_triggers: { label: 'Desses, degradados', color: 'var(--warning)' },
} satisfies ChartConfig

export function TriggerChart({ stats }: { stats: Stats }) {
  return (
    <section className="panel min-w-0 space-y-4" aria-label="Disparos por intervalo">
      <div>
        <h2 className="section-title">Disparos por {stats.bucket === 'hour' ? 'hora' : 'dia'}</h2>
        <p className="mt-2 text-xs text-muted-foreground">
          Fuso dos intervalos: {stats.timezone}. Disparos degradados fazem parte do total.
        </p>
      </div>
      <div className="flex flex-wrap gap-4 text-xs">
        <span className="flex items-center gap-2">
          <span className="size-3 rounded-sm bg-primary" />
          Todos os disparos
        </span>
        <span className="flex items-center gap-2">
          <span className="size-3 rounded-sm bg-warning" />
          Desses, degradados
        </span>
      </div>
      {stats.series.length ? (
        <ChartContainer config={config} className="h-64 w-full sm:h-80">
          <BarChart
            accessibilityLayer
            data={stats.series}
            margin={{ top: 16, right: 8, bottom: 8, left: -20 }}
          >
            <CartesianGrid vertical={false} />
            <XAxis
              dataKey="start"
              tickLine={false}
              axisLine={false}
              minTickGap={20}
              tickFormatter={(value) => bucketLabel(String(value), stats.bucket, stats.timezone)}
            />
            <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
            <ChartTooltip
              content={
                <ChartTooltipContent
                  labelFormatter={(value) =>
                    bucketLabel(String(value), stats.bucket, stats.timezone, true)
                  }
                />
              }
            />
            <Bar
              dataKey="triggers"
              fill="var(--color-triggers)"
              radius={[3, 3, 0, 0]}
              isAnimationActive={false}
            />
            <Bar
              dataKey="degraded_triggers"
              fill="var(--color-degraded_triggers)"
              radius={[3, 3, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ChartContainer>
      ) : (
        <p className="py-8 text-sm text-muted-foreground">Nenhum intervalo informado.</p>
      )}
      <details className="border-t pt-3">
        <summary className="min-h-11 cursor-pointer py-3 text-sm">Ver dados do gráfico</summary>
        <div role="region" aria-label="Dados do gráfico" tabIndex={0} className="overflow-x-auto">
          <table className="w-full min-w-[340px] text-left text-sm">
            <thead>
              <tr className="border-b">
                <th scope="col" className="p-2">
                  Intervalo
                </th>
                <th scope="col" className="p-2">
                  Disparos
                </th>
                <th scope="col" className="p-2">
                  Degradados
                </th>
              </tr>
            </thead>
            <tbody>
              {stats.series.map((row) => (
                <tr key={row.start} className="border-b last:border-0">
                  <td className="p-2">
                    <time dateTime={row.start}>
                      {bucketLabel(row.start, stats.bucket, stats.timezone, true)}
                    </time>
                  </td>
                  <td className="p-2 tabular-nums">{row.triggers}</td>
                  <td className="p-2 tabular-nums">{row.degraded_triggers}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  )
}
