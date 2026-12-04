import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import alarm from '../../../../contracts/api/examples/device.alarm.json'
import forwarded from '../../../../contracts/api/examples/commands/command.forwarded.json'
import history from '../../../../contracts/api/examples/commands/commands.list.json'
import type { components } from '../../api/schema'
import { commandAvailability, commandErrorMessage } from '../../lib/commands'
import { ApiError, type Command } from '../../api/client'
import { CentralCard } from './CentralCard'
import { CommandControls } from './CommandControls'
import { CommandHistory } from './CommandHistory'

describe('controle da central', () => {
  it.each([
    ['DESARMADA', 'ARM'],
    ['ARMADA', 'DISARM'],
    ['ATRASO', 'DISARM'],
    ['DISPARO', 'DISARM'],
  ])('oferece a ação conforme o estado reportado %s', (central_state, type) => {
    expect(commandAvailability({ ...alarm, central_state })).toEqual({ type, reason: null })
  })
  it.each([
    [false, 'ARMADA', 'offline'],
    [true, null, 'primeiro retrato'],
    [true, 'NOVO', 'desconhecido'],
  ])('desabilita e explica online=%s estado=%s', (online, central_state, message) => {
    const device = { ...alarm, online, central_state } as components['schemas']['DeviceOverview']
    const client = new QueryClient()
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <CommandControls device={device} commandsReady />
      </QueryClientProvider>,
    )
    expect(html).toContain(message)
    expect(html).toContain('disabled')
    client.clear()
  })
  it('mostra pendência, bloqueia a ação e preserva o estado do overview', () => {
    const client = new QueryClient()
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <CentralCard device={{ ...alarm, central_state: 'DESARMADA' }}>
          <CommandControls
            device={{ ...alarm, central_state: 'DESARMADA' }}
            commandsReady
            pending={forwarded as Command}
          />
        </CentralCard>
      </QueryClientProvider>,
    )
    expect(html).toContain('Desarmada')
    expect(html).toContain('Aguardando a central')
    expect(html).toContain('disabled')
    client.clear()
  })
  it('limita o histórico a cinco e mostra motivo, horário e solicitante', () => {
    const commands = [...history, ...history].map((item, index) => ({
      ...item,
      cmd_id: String(index),
    })) as Command[]
    const html = renderToStaticMarkup(<CommandHistory commands={commands} />)
    expect(html.match(/<li /g)).toHaveLength(5)
    expect(html).toContain('Pedido por')
    expect(html).toContain('A central simulada recusou')
    expect(html).toContain('<time')
    expect(renderToStaticMarkup(<CommandHistory commands={[]} />)).toContain(
      'Nenhum comando enviado',
    )
  })
  it.each([
    [0, 'confirmar o envio'],
    [404, 'não foi encontrado'],
    [409, 'comando em andamento'],
    [422, 'recusou os dados'],
    [503, 'sem conexão com o broker'],
  ])('explica a falha HTTP %s', (status, text) => {
    expect(commandErrorMessage(new ApiError(status, 'erro'))).toContain(text)
  })
})
