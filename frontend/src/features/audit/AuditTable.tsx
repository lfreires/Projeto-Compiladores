import { CheckCircle2, XCircle } from 'lucide-react'
import type { Audit } from '../../api/client'
import { auditActionLabel } from '../../lib/domain'
import { dateTime } from '../../lib/format'

export function AuditTable({ records }: { records: Audit[] }) {
  return (
    <div
      className="panel overflow-x-auto"
      role="region"
      aria-label="Tabela de auditoria com rolagem horizontal"
      tabIndex={0}
    >
      <table className="w-full min-w-[680px] text-left text-sm">
        <caption className="sr-only">Registros de auditoria, mais recentes primeiro</caption>
        <thead>
          <tr className="border-b text-xs text-muted-foreground">
            {['Horário', 'Usuário', 'Ação', 'Alvo', 'Resultado', 'IP'].map((label) => (
              <th key={label} scope="col" className="p-3 font-medium">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.id} className="border-b last:border-0">
              <td className="p-3 tabular-nums whitespace-nowrap">
                <time dateTime={record.at}>{dateTime(record.at)}</time>
              </td>
              <td className="max-w-48 break-words p-3">{record.username ?? 'Não informado'}</td>
              <td className="p-3">{auditActionLabel(record.action)}</td>
              <td className="max-w-48 break-words p-3">{record.target ?? '—'}</td>
              <td className="p-3">
                <span
                  className={`inline-flex items-center gap-2 whitespace-nowrap ${record.success ? 'text-ok' : 'text-warning'}`}
                >
                  {record.success ? (
                    <CheckCircle2 size={16} aria-hidden="true" />
                  ) : (
                    <XCircle size={16} aria-hidden="true" />
                  )}
                  {record.success ? 'Sucesso' : 'Falha'}
                </span>
              </td>
              <td className="p-3 tabular-nums whitespace-nowrap">
                {record.source_ip ?? 'Não informado'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
