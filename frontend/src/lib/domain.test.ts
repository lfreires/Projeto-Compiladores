import { describe, expect, it } from 'vitest'
import { centralPresentation, eventPresentation, originLabel, zonePresentation } from './domain'
import { zoneInfo } from './zones'
import { commandPresentation, commandReason } from './domain'

describe('apresentação de todos os estados do contrato MQTT e tipos de evento da API', () => {
  it.each([
    ['VIGIA', 'Vigiando', 'ok'],
    ['MONITORA', 'Monitorando', 'neutral'],
    ['ISOLADA', 'Isolada — cobertura reduzida', 'muted'],
    ['CONFIRMA', 'Alarme — aguardando confirmação', 'alarm'],
    ['AL_NORMAL', 'Alarme confirmado', 'alarm'],
    ['AL_DEG', 'Alarme degradado', 'alarm'],
  ])('zona %s tem texto, tom e ícone', (value, label, tone) => {
    expect(zonePresentation(value)).toMatchObject({ label, tone })
    expect(zonePresentation(value).icon).toBeDefined()
  })
  it.each([
    ['DESARMADA', 'Desarmada', 'neutral'],
    ['ARMADA', 'Armada', 'ok'],
    ['ATRASO', 'Atraso em contagem', 'warning'],
    ['DISPARO', 'Disparo', 'alarm'],
  ])('central %s tem texto, tom e ícone', (value, label, tone) => {
    expect(centralPresentation(value)).toMatchObject({ label, tone })
    expect(centralPresentation(value).icon).toBeDefined()
  })
  it.each([
    ['zone_state_changed', 'Estado da zona alterado'],
    ['central_state_changed', 'Estado da central alterado'],
    ['fault', 'Falha reportada'],
    ['device_online', 'Central conectada'],
    ['device_offline', 'Central desconectada'],
  ])('evento %s tem rótulo legível', (value, label) => {
    expect(eventPresentation(value).label).toBe(label)
    expect(eventPresentation(value).icon).toBeDefined()
  })
  it('mantém estados ausentes e desconhecidos visíveis, sem inferir estado', () => {
    expect(centralPresentation(null).label).toBe('Sem dados')
    expect(zonePresentation('NOVO').label).toContain('Desconhecido')
    expect(eventPresentation('NOVO').label).toContain('Desconhecido')
    expect(zonePresentation('toString').label).toContain('Desconhecido')
    expect(zonePresentation('CONFIRMA').pulse).toBe(true)
  })
  it.each([
    [1, ['Presença', 'Óptico']],
    [2, ['Porta (reed)', 'Ultrassom']],
    [3, ['Vibração', 'Infravermelho']],
    [4, ['Som', 'Toque']],
  ])('zona %s mantém os sensores A/B definidos', (zone, sensors) =>
    expect(zoneInfo(Number(zone)).sensors).toEqual(sensors),
  )
  it('trata zona desconhecida e traduz origens', () => {
    expect(zoneInfo(9).name).toBe('Zona 9')
    expect(['debug', 'fpga', 'backend', null].map(originLabel)).toEqual([
      'Depuração',
      'FPGA',
      'Servidor',
      'Não informada',
    ])
  })
})

describe('apresentação dos comandos', () => {
  it.each([
    ['PENDING', 'Enviando…', 'neutral'],
    ['FORWARDED', 'Aguardando a central…', 'warning'],
    ['CONFIRMED', 'Confirmado', 'ok'],
    ['REFUSED', 'Recusado', 'warning'],
    ['EXPIRED', 'Expirado antes de chegar', 'warning'],
    ['INVALID', 'Recusado pelo gateway', 'warning'],
    ['NO_RESPONSE', 'Sem confirmação', 'warning'],
  ])('%s tem rótulo, tom e ícone', (status, label, tone) => {
    expect(commandPresentation(status)).toMatchObject({ label, tone })
    expect(commandPresentation(status).icon).toBeDefined()
  })
  it.each([
    'debug_refused',
    'central_silent',
    'gateway_silent',
    'expired',
    'clock_not_synced',
    'bad_payload',
    'duplicate',
  ])('explica o motivo %s', (reason) => {
    expect(commandReason(reason)).not.toBe(reason)
    expect(commandReason(reason)).toBeTruthy()
  })
  it('preserva motivos e estados desconhecidos sem inventar sucesso', () => {
    expect(commandReason('motivo_novo')).toBe('motivo_novo')
    expect(commandReason(null)).toBeNull()
    expect(commandReason('toString')).toBe('toString')
    expect(commandPresentation('NOVO').label).toContain('Desconhecido')
  })
})
