import { TriangleAlert } from 'lucide-react'
import { Button } from './ui/button'
export function ErrorState({
  retry,
  message = 'Não foi possível carregar os dados.',
}: {
  retry: () => void
  message?: string
}) {
  return (
    <div role="alert" className="panel space-y-3">
      <p className="flex items-center gap-2">
        <TriangleAlert size={18} aria-hidden="true" />
        {message}
      </p>
      <Button variant="outline" className="min-h-11 px-4" onClick={retry}>
        Tentar novamente
      </Button>
    </div>
  )
}
