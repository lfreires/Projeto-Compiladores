import { format, formatDistanceToNow, isValid, parseISO } from 'date-fns'
import { ptBR } from 'date-fns/locale'

export function dateTime(value: string | null) {
  if (!value) return 'Não informado'
  const date = parseISO(value)
  return isValid(date) ? format(date, 'dd/MM/yyyy HH:mm:ss', { locale: ptBR }) : 'Horário inválido'
}
export function relativeTime(value: string | null) {
  if (!value) return 'Nenhuma mensagem recebida'
  const date = parseISO(value)
  return isValid(date)
    ? `Atualizado ${formatDistanceToNow(date, { addSuffix: true, locale: ptBR })}`
    : 'Horário inválido'
}
