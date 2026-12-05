import { FlaskConical } from 'lucide-react'
import type { Stats } from '../../api/client'
import { hasHiddenTests } from '../../lib/statistics'
import { Button } from '../../components/ui/button'

export function HiddenTestsNotice({ stats, onInclude }: { stats: Stats; onInclude: () => void }) {
  if (!hasHiddenTests(stats)) return null
  return (
    <div
      role="status"
      className="panel flex flex-wrap items-center justify-between gap-4 border-warning"
    >
      <p className="flex items-center gap-2 text-sm">
        <FlaskConical aria-hidden="true" size={18} />
        Há {stats.hidden_test_triggers} disparos de teste ocultos
      </p>
      <Button className="min-h-11 px-4" variant="outline" onClick={onInclude}>
        Incluir testes
      </Button>
    </div>
  )
}
