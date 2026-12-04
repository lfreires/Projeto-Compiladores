import { useSyncExternalStore } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import { useMe } from '../api/queries'
import { sessionRevoked, subscribeSession } from '../api/session'
import { loginPath } from '../lib/auth'
import { LoadingState } from '../components/LoadingState'
import { ErrorState } from '../components/ErrorState'

export function ProtectedRoute() {
  const revoked = useSyncExternalStore(subscribeSession, sessionRevoked, sessionRevoked)
  const me = useMe()
  const location = useLocation()
  if (revoked)
    return (
      <Navigate replace to={loginPath(`${location.pathname}${location.search}${location.hash}`)} />
    )
  if (me.isPending)
    return (
      <div className="mx-auto max-w-xl p-6">
        <LoadingState />
      </div>
    )
  if (me.isError)
    return (
      <div className="mx-auto max-w-xl p-6">
        <ErrorState
          message="Não foi possível verificar sua sessão."
          retry={() => void me.refetch()}
        />
      </div>
    )
  return <Outlet />
}
