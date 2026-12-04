import { ApiError } from '../../api/errors'
import { useAudit } from '../../api/queries'
import { PageHeading } from '../../components/PageHeading'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { EmptyState } from '../../components/EmptyState'
import { AuditTable } from './AuditTable'

export function Audit() {
  const audit = useAudit()
  return (
    <>
      <PageHeading
        title="Auditoria"
        description="Acessos e comandos registrados pelo servidor. Até 50 registros, mais recentes primeiro."
      />
      {audit.isPending ? (
        <LoadingState />
      ) : audit.isError ? (
        audit.error instanceof ApiError && audit.error.status === 403 ? (
          <EmptyState
            title="Sem permissão"
            detail="A auditoria está disponível apenas para administradores."
          />
        ) : (
          <ErrorState
            message="Não foi possível carregar a auditoria."
            retry={() => void audit.refetch()}
          />
        )
      ) : !audit.data.length ? (
        <EmptyState
          title="Nenhum registro de auditoria"
          detail="Os próximos acessos e comandos aparecerão aqui."
        />
      ) : (
        <AuditTable records={audit.data} />
      )}
    </>
  )
}
