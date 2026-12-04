import { Inbox } from 'lucide-react'
export function EmptyState({ title, detail }: { title: string; detail?: string }) {
  return (
    <div className="rounded-xl border border-dashed p-8 text-center">
      <Inbox className="mx-auto mb-3 text-muted-foreground" aria-hidden="true" />
      <p className="font-medium">{title}</p>
      {detail && <p className="mt-2 text-sm text-muted-foreground">{detail}</p>}
    </div>
  )
}
