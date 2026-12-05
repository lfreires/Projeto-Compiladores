import type { ReactNode } from 'react'

type PageHeadingProps = {
  title: string
  description: string
  children?: ReactNode
}

export function PageHeading({ title, description, children }: PageHeadingProps) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="eyebrow mb-2">Monitoramento</p>
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{description}</p>
      </div>
      {children}
    </div>
  )
}
