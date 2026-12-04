import { Skeleton } from './ui/skeleton'
export function LoadingState() {
  return (
    <div role="status" aria-label="Carregando dados" className="panel space-y-4">
      <span className="sr-only">Carregando dados…</span>
      <Skeleton className="h-5 w-40" />
      <Skeleton className="h-16 w-full" />
      <Skeleton className="h-5 w-3/5" />
    </div>
  )
}
