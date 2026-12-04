import type { components } from '../../api/schema'
import { EmptyState } from '../../components/EmptyState'
import { EventRow } from './EventRow'
export function EventTable({ events }: { events: components['schemas']['EventOut'][] }) {
  if (events.length === 0)
    return (
      <EmptyState
        title="Nenhum evento encontrado"
        detail="Novos registros aparecerão aqui conforme forem recebidos. No histórico, confira também a opção de incluir testes."
      />
    )
  return (
    <>
      <div className="space-y-3 md:hidden">
        {events.map((event) => (
          <EventRow key={event.id} event={event} mobile />
        ))}
      </div>
      <div className="hidden overflow-hidden rounded-xl border bg-card md:block">
        <table className="w-full table-fixed text-left text-sm">
          <caption className="sr-only">
            Eventos recebidos da central, mais recentes primeiro
          </caption>
          <thead className="bg-muted/40 text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="w-[37%] p-4 font-medium">
                Evento / estado
              </th>
              <th scope="col" className="w-[8%] p-4 font-medium">
                Zona
              </th>
              <th scope="col" className="w-[32%] p-4 font-medium">
                Horário do dispositivo / recebimento
              </th>
              <th scope="col" className="p-4 font-medium">
                Origem / incidente
              </th>
            </tr>
          </thead>
          <tbody>
            {events.map((event) => (
              <EventRow key={event.id} event={event} />
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
