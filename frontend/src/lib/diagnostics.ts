const numberFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })
const numeric = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value)
export const kilobytes = (value: unknown) =>
  numeric(value) && value >= 0 ? `${numberFormat.format(value / 1000)} kB` : 'Não informado'
export const diagnosticCount = (value: unknown) =>
  numeric(value) && value >= 0 ? numberFormat.format(value) : 'Não informado'
export function wifiSignal(value: unknown) {
  if (!numeric(value) || value < -127 || value > 0) return 'Não informado'
  const quality = value >= -60 ? 'Bom' : value >= -75 ? 'Regular' : 'Fraco'
  return `${numberFormat.format(value)} dBm · ${quality}`
}
export function uptime(value: unknown) {
  if (!numeric(value) || value < 0) return 'Não informado'
  const seconds = Math.floor(value / 1000)
  const days = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  return [
    days ? `${days} d` : '',
    hours ? `${hours} h` : '',
    minutes ? `${minutes} min` : '',
    `${seconds % 60} s`,
  ]
    .filter(Boolean)
    .join(' ')
}
