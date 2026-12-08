import { Outlet } from 'react-router'
import { useMe } from '../api/queries'
import { EmptyState } from '../components/EmptyState'
import { PageHeading } from '../components/PageHeading'

export function DiagnosticsAccess() {
  const me = useMe()
  if (me.data?.role !== 'admin')
    return (
      <>
        <PageHeading title="Diagnóstico" description="Saúde do gateway e informações da conexão." />
        <EmptyState
          title="Sem permissão"
          detail="O diagnóstico está disponível apenas para administradores."
        />
      </>
    )
  return <Outlet />
}
