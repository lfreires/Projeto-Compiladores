import { ApiError } from '../api/errors'
import type { components } from '../api/schema'
import { waitMessage } from './auth'

export function commandAvailability(device: components['schemas']['DeviceOverview']) {
  const state = device.central_state
  const type: components['schemas']['CommandType'] | null =
    state === 'DESARMADA'
      ? 'ARM'
      : state === 'ARMADA' || state === 'ATRASO' || state === 'DISPARO'
        ? 'DISARM'
        : null
  const reason = !device.online
    ? 'Central offline. Comandos indisponíveis.'
    : state === null
      ? 'Aguardando o primeiro retrato da central.'
      : type === null
        ? 'Estado da central desconhecido. Comandos indisponíveis.'
        : null
  return { type, reason }
}

export function commandErrorMessage(error: Error) {
  if (!(error instanceof ApiError) || error.status === 0)
    return 'Não foi possível confirmar o envio. Reenvie o mesmo pedido para consultar ou concluir o envio.'
  if (error.status === 503) return 'O servidor está sem conexão com o broker. Tente novamente.'
  if (error.status === 403) return 'Senha incorreta'
  if (error.status === 429) return waitMessage(error.retryAfterS)
  if (error.status === 404) return 'A central ou o comando não foi encontrado. Atualize os dados.'
  if (error.status === 409)
    return 'Já existe um comando em andamento ou este identificador já foi usado.'
  if (error.status === 422)
    return 'O servidor recusou os dados do pedido. Nenhum novo pedido foi enviado.'
  return 'O servidor não conseguiu concluir o pedido. Reenvie o mesmo pedido para conferir o resultado.'
}
