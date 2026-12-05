import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'
import admin from '../../../contracts/api/examples/auth/me.admin.json'
import resident from '../../../contracts/api/examples/auth/me.morador.json'
import records from '../../../contracts/api/examples/auth/audit.list.json'
import { AppRoutes } from './AppRoutes'
import { MobileNav } from './MobileNav'
import { Sidebar } from './Sidebar'
import { queryKeys } from '../api/queries'
import { ApiError } from '../api/errors'
import { expireSession, resumeSession } from '../api/session'
import { AuditTable } from '../features/audit/AuditTable'

afterEach(() => {
  vi.unstubAllGlobals()
  resumeSession()
})
function render(path: string, client: QueryClient, content = <AppRoutes />) {
  vi.stubGlobal('document', { documentElement: { classList: { contains: () => true } } })
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>{content}</MemoryRouter>
    </QueryClientProvider>,
  )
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
  expect(html).toContain(user.display_name)
  expect(html).toContain('Sair')
  client.clear()
})
it('acesso direto de morador à auditoria mostra sem permissão e nunca a tabela', () => {
  const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
  client.setQueryData(queryKeys.me, resident)
  client
    .getQueryCache()
    .build(client, { queryKey: queryKeys.audit(50) })
    .setState({ status: 'error', error: new ApiError(403, 'Sem permissão.') })
  const html = render('/auditoria', client)
  expect(html).toContain('Sem permissão')
  expect(html).not.toContain('<table')
  client.clear()
})
it('admin acessa auditoria mesmo sem centrais cadastradas', () => {
  const client = new QueryClient()
  client.setQueryData(queryKeys.me, admin)
  client.setQueryData(queryKeys.audit(50), records)
  client.setQueryData(queryKeys.devices, [])
  const html = render('/auditoria', client)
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
