import { Lock } from 'lucide-react'
import type { components } from '../../api/schema'
import type { Command } from '../../api/client'
import { Button } from '../../components/ui/button'
import { StatusBadge } from '../../components/StatusBadge'
import { commandPresentation, commandReason, commandTypeLabel } from '../../lib/domain'
import { commandErrorMessage } from '../../lib/commands'
import { useCommandControl } from './useCommandControl'
import { DisarmDialog } from './DisarmDialog'

export function CommandControls({
  device,
  pending,
  commandsReady,
}: {
  device: components['schemas']['DeviceOverview']
  pending?: Command
  commandsReady: boolean
}) {
  const control = useCommandControl(device, pending, commandsReady)
  return (
    <div className="mt-5 space-y-4 border-t pt-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <h3 className="text-sm font-semibold">Controle da central</h3>
          <p className="text-xs text-muted-foreground">
            O estado só muda após o retrato reportado pela central.
          </p>
        </div>
        {(control.retryType ?? control.availability.type) === 'DISARM' ? (
          <DisarmDialog
            deviceId={device.id}
            disabled={control.blocked}
            pending={control.mutation.isPending}
            retry={control.retryAvailable}
            error={control.mutation.error}
            clearError={() => {
              if (!control.retryAvailable) control.mutation.reset()
            }}
            confirm={(password) =>
              control.retryAvailable ? control.retry(password) : control.start(true, password)
            }
          />
        ) : (
          <Button
            className="min-h-11 px-4"
            disabled={control.blocked || control.retryAvailable}
            onClick={() => void control.start()}
          >
            <Lock aria-hidden="true" /> Armar
          </Button>
        )}
      </div>
      {control.availability.reason && (
        <p className="text-sm text-muted-foreground">{control.availability.reason}</p>
      )}
      {!commandsReady && (
        <p className="text-sm text-muted-foreground">
          Aguardando a consulta de comandos antes de enviar.
        </p>
      )}
      <div role="status" aria-live="polite" aria-atomic="true" className="space-y-2">
        {control.mutation.isPending ? (
          <StatusBadge status={commandPresentation('PENDING')} />
        ) : control.current ? (
          <>
            <p className="text-xs text-muted-foreground">
              Pedido: {commandTypeLabel(control.current.type)}
            </p>
            <StatusBadge status={commandPresentation(control.current.status)} />
            {control.current.reason && (
              <p className="text-sm">{commandReason(control.current.reason)}</p>
            )}
          </>
        ) : null}
        {control.conflict && (
          <p className="text-sm">
            {control.current?.terminal
              ? 'O comando que já estava em andamento foi concluído.'
              : 'Já existe um comando em andamento. Acompanhando o pedido existente.'}
          </p>
        )}
        {control.tracked.isError && (
          <div className="space-y-2">
            <p className="text-sm">
              Não foi possível consultar o resultado. O pedido não foi reenviado.
            </p>
            <Button
              variant="outline"
              className="min-h-11 px-4"
              onClick={() => void control.tracked.refetch()}
            >
              Consultar resultado
            </Button>
          </div>
        )}
      </div>
      {control.mutation.isError && !control.conflict && (
        <div role="alert" className="space-y-3">
          <p className="text-sm">{commandErrorMessage(control.mutation.error)}</p>
          {control.retryAvailable && control.retryType === 'ARM' && (
            <Button
              variant="outline"
              className="min-h-11 px-4"
              disabled={control.blocked}
              onClick={() => void control.retry()}
            >
              Reenviar o mesmo pedido
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
