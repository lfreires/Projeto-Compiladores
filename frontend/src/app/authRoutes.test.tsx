import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToPipeableStream, renderToStaticMarkup } from 'react-dom/server'
import { PassThrough } from 'node:stream'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'
import admin from '../../../contracts/api/examples/auth/me.admin.json'
import resident from '../../../contracts/api/examples/auth/me.morador.json'
import records from '../../../contracts/api/examples/auth/audit.list.json'
import maintenance from '../../../contracts/api/examples/device.maintenance.json'
import { AppRoutes } from './AppRoutes'
import { MobileNav } from './MobileNav'
import { Sidebar } from './Sidebar'
import { queryKeys } from '../api/queries'
import { ApiError } from '../api/errors'
import { expireSession, resumeSession } from '../api/session'
import { AuditTable } from '../features/audit/AuditTable'
import { navigationSearch } from './navigation'

afterEach(() => {
  vi.unstubAllGlobals()
  resumeSession()
})
function tree(path: string, client: QueryClient, content = <AppRoutes />) {
  vi.stubGlobal('document', { documentElement: { classList: { contains: () => true } } })
  return (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>{content}</MemoryRouter>
    </QueryClientProvider>
  )
}
function render(path: string, client: QueryClient, content = <AppRoutes />) {
  return renderToStaticMarkup(tree(path, client, content))
}
function renderAsync(path: string, client: QueryClient) {
  return new Promise<string>((resolve, reject) => {
    const output = new PassThrough()
    let html = ''
    output.on('data', (chunk: Buffer) => (html += chunk.toString()))
    output.on('end', () => resolve(html))
    output.on('error', reject)
    const stream = renderToPipeableStream(tree(path, client), {
      onAllReady: () => stream.pipe(output),
      onError: reject,
    })
  })
}

it('não mostra dados em cache antes de verificar a sessão', () => {
  const client = new QueryClient()
  client.setQueryData(['devices'], [{ id: 'central-secreta' }])
  const html = render('/', client)
  expect(html).not.toContain('central-secreta')
  expect(html).not.toContain('Painel da central')
  client.clear()
})
it('uma sessão revogada nunca renderiza o shell, mesmo com dados antigos no cache', () => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, admin)
  client.setQueryData(['devices'], [{ id: 'central-secreta' }])
  expireSession()
  const html = render('/historico', client)
  expect(html).not.toContain('central-secreta')
  expect(html).not.toContain('Sair')
  client.clear()
})
it.each([admin, resident])('menu móvel e lateral respeitam o papel $role', (user) => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, user)
  const html = render(
    '/',
    client,
    <>
      <Sidebar />
      <MobileNav open onNavigate={() => {}} />
    </>,
  )
  expect(html.includes('Auditoria')).toBe(user.role === 'admin')
  expect(html.includes('Diagnóstico')).toBe(user.role === 'admin')
  expect(html).toContain(user.display_name)
  expect(html).toContain('Sair')
  client.clear()
})
it('morador acessa Diagnóstico direto sem montar consultas da central nem ler diag em cache', () => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, resident)
  client.setQueryData(queryKeys.devices, [maintenance])
  const fetch = vi.fn()
  vi.stubGlobal('fetch', fetch)
  const html = render('/diagnostico', client)
  expect(html).toContain('Sem permissão')
  expect(html).not.toContain('176,9 kB')
  expect(client.getQueryState(queryKeys.device('central-01'))).toBeUndefined()
  expect(fetch).not.toHaveBeenCalled()
  client.clear()
})
it.each([maintenance.diag, null])('admin acessa Diagnóstico com e sem diag', async (diag) => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, admin)
  client.setQueryData(queryKeys.devices, [maintenance])
  client.setQueryData(queryKeys.device('central-01'), { ...maintenance, diag })
  const html = await renderAsync('/diagnostico', client)
  expect(html).toContain(diag ? '176,9 kB' : 'Aguardando diagnóstico')
  expect(html).toContain('Watchdog de tarefa')
  expect(html).not.toContain('Sem permissão')
  if (!diag) expect(html).toContain('O diagnóstico chega a cada 30 segundos.')
  client.clear()
})
it('Histórico carregado sob demanda preserva a central e os filtros da URL', async () => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, admin)
  client.setQueryData(queryKeys.devices, [maintenance])
  const html = await renderAsync('/historico?device_id=central-01&period=custom', client)
  expect(html).toContain('Histórico de eventos')
  expect(html).toContain('Escolha o intervalo')
  expect(html).toContain('central-01')
  client.clear()
})
it('links dos menus só levam central e parâmetros de fixtures', () => {
  const search =
    '?device_id=central-sim&fixture=maintenance&command=refuse&login=blocked&disarm=blocked&zone=2&type=fault&period=7d&start=2026-12-01T00:00:00Z&end=2026-12-05T00:00:00Z&include_test=false'
  expect(navigationSearch(search)).toBe(
    '?device_id=central-sim&fixture=maintenance&command=refuse&login=blocked&disarm=blocked',
  )
  expect(navigationSearch('?zone=2')).toBe('')
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, admin)
  const html = render(
    `/historico${search}`,
    client,
    <>
      <Sidebar />
      <MobileNav open onNavigate={() => {}} />
    </>,
  )
  expect(html).toContain('device_id=central-sim')
  expect(html).toContain('fixture=maintenance')
  for (const [, href] of html.matchAll(/href="([^"]+)"/g)) {
    const params = new URL(href.replaceAll('&amp;', '&'), 'http://test').searchParams
    for (const key of ['zone', 'type', 'period', 'start', 'end', 'include_test'])
      expect(params.has(key)).toBe(false)
  }
  client.clear()
})
it('acesso direto de morador à auditoria mostra sem permissão e nunca a tabela', async () => {
  const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
  client.setQueryData(queryKeys.me, resident)
  client
    .getQueryCache()
    .build(client, { queryKey: queryKeys.audit(50) })
    .setState({ status: 'error', error: new ApiError(403, 'Sem permissão.') })
  const html = await renderAsync('/auditoria', client)
  expect(html).toContain('Sem permissão')
  expect(html).not.toContain('<table')
  client.clear()
})
it('admin acessa auditoria mesmo sem centrais cadastradas', async () => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, admin)
  client.setQueryData(queryKeys.audit(50), records)
  client.setQueryData(queryKeys.devices, [])
  const html = await renderAsync('/auditoria', client)
  expect(html).toContain('<table')
  expect(html).toContain('Senha incorreta no desarme')
  expect(html).not.toContain('Nenhuma central cadastrada')
  client.clear()
})
it('auditoria mostra campos nulos e ações desconhecidas sem quebrar', () => {
  const html = renderToStaticMarkup(
    <AuditTable
      records={[
        { ...records[0], username: null, source_ip: null, target: null, action: 'futura_acao' },
      ]}
    />,
  )
  expect(html).toContain('futura_acao')
  expect(html).toContain('Não informado')
  expect(html).toContain('Sucesso')
})
