import type { components } from '../../api/schema'
import { EmptyState } from '../../components/EmptyState'
import { ZoneCard } from './ZoneCard'
export function ZoneGrid({ device }: { device: components['schemas']['DeviceOverview'] }) {
  return (
    <section aria-label="Zonas monitoradas">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="section-title">Zonas monitoradas</h2>
        <span className="text-xs text-muted-foreground">
          {device.zones.length} zonas reportadas
        </span>
      </div>
      {device.zones.length === 0 ? (
        <EmptyState
          title="Aguardando o primeiro retrato"
          detail="A central está cadastrada, mas ainda não informou o estado das zonas."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[...device.zones]
            .sort((a, b) => a.zone - b.zone)
            .map((zone) => (
              <ZoneCard key={zone.zone} zone={zone} test={device.state_test === true} />
            ))}
        </div>
      )}
    </section>
  )
}
