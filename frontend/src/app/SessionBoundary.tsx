import { useEffect, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { bindSessionCache } from '../api/session'

export function SessionBoundary({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  useEffect(() => bindSessionCache(client), [client])
  return children
}
