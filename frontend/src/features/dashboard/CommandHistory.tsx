import { UserRound } from 'lucide-react'
import type { Command } from '../../api/client'
import { StatusBadge } from '../../components/StatusBadge'
import { EmptyState } from '../../components/EmptyState'
import { commandPresentation, commandReason, commandTypeLabel } from '../../lib/domain'
import { dateTime } from '../../lib/format'

export function CommandHistory({ commands }: { commands: Command[] }) {
  if (!commands.length)
    return (
      <EmptyState
        title="Nenhum comando enviado"
        detail="Os últimos cinco pedidos aparecerão aqui."
      />
    )
  return (
    <ol className="divide-y rounded-xl border bg-card">
      {commands.slice(0, 5).map((command) => (
        <li key={command.cmd_id} className="space-y-2 p-4 sm:px-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">{commandTypeLabel(command.type)}</p>
            <StatusBadge status={commandPresentation(command.status)} />
          </div>
          {command.reason && <p className="text-sm">{commandReason(command.reason)}</p>}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted-foreground">
            <time dateTime={command.issued_at} className="tabular-nums">
              {dateTime(command.issued_at)}
            </time>
            <span className="badge tone-muted max-w-full break-all">
              <UserRound size={14} className="shrink-0" aria-hidden="true" />
              Pedido por {command.requested_by}
            </span>
          </div>
        </li>
      ))}
    </ol>
  )
}
