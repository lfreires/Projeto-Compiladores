import { LogOut } from 'lucide-react'
import { useLogout, useMe } from '../api/queries'
import { Button } from '../components/ui/button'
import { roleLabel } from '../lib/domain'

export function UserMenu() {
  const me = useMe()
  const logout = useLogout()
  return (
    <div className="space-y-2">
      <div className="flex min-w-0 flex-wrap items-center gap-3">
        <span className="max-w-48 truncate text-sm font-medium">{me.data?.display_name}</span>
        <span className="rounded-md border px-2 py-1 text-xs text-muted-foreground">
          {roleLabel(me.data?.role)}
        </span>
        <Button
          variant="outline"
          className="min-h-11 px-3"
          disabled={logout.isPending}
          onClick={() => logout.mutate()}
        >
          <LogOut aria-hidden="true" />
          {logout.isPending ? 'Saindo…' : 'Sair'}
        </Button>
      </div>
      {logout.isError && (
        <p role="alert" className="text-sm text-alarm">
          Não foi possível encerrar a sessão. Tente sair novamente.
        </p>
      )}
    </div>
  )
}
