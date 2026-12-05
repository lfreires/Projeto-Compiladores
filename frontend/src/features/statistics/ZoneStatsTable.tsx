import type { Stats } from '../../api/client'
import { duration } from '../../lib/statistics'

export function ZoneStatsTable({ stats }: { stats: Stats }) {
  return (
    <section className="panel space-y-4" aria-label="Estatísticas por zona">
      <h2 className="section-title">Por zona</h2>
      <p className="text-xs text-muted-foreground">
        Um incidente pode envolver várias zonas. A posição destaca as zonas com mais disparos.
      </p>
      <div role="region" aria-label="Tabela por zona" tabIndex={0} className="overflow-x-auto">
        <table className="w-full min-w-[430px] text-left text-sm">
          <caption className="sr-only">
            Disparos, disparos degradados e tempo em falha por zona
          </caption>
          <thead>
            <tr className="border-b text-xs text-muted-foreground">
              {['Zona', 'Disparos', 'Degradados', 'Tempo em falha'].map((label) => (
                <th key={label} scope="col" className="p-3">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {stats.by_zone.map((zone) => {
              const rank = stats.top_zones.indexOf(zone.zone)
              return (
                <tr
                  key={zone.zone}
                  className={`border-b last:border-0 ${rank >= 0 ? 'bg-muted/40' : ''}`}
                >
                  <th scope="row" className="p-3 font-medium whitespace-nowrap">
                    Zona {zone.zone}{' '}
                    {rank >= 0 && (
                      <span
                        className="ml-2 rounded border px-1.5 py-1 text-xs"
                        aria-label={`Posição ${rank + 1} em disparos`}
                      >
                        #{rank + 1}
                      </span>
                    )}
                  </th>
                  <td className="p-3 tabular-nums">{zone.triggers}</td>
                  <td className="p-3 tabular-nums">{zone.degraded_triggers}</td>
                  <td className="p-3 tabular-nums whitespace-nowrap">{duration(zone.fault_s)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {!stats.by_zone.length && (
          <p className="py-4 text-sm text-muted-foreground">Nenhuma zona neste resultado.</p>
        )}
      </div>
    </section>
  )
}
