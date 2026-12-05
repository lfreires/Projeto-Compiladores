import { Route, Routes } from 'react-router'
import { AppShell } from './AppShell'
import { ProtectedRoute } from './ProtectedRoute'
import { DeviceWorkspace } from './DeviceWorkspace'
import { Login } from '../features/auth/Login'
import { Dashboard } from '../features/dashboard/Dashboard'
import { History } from '../features/history/History'
import { Audit } from '../features/audit/Audit'
import { lazy, Suspense } from 'react'
import { LoadingState } from '../components/LoadingState'
import { DiagnosticsAccess } from './DiagnosticsAccess'
import { Diagnostics } from '../features/diagnostics/Diagnostics'

const Statistics = lazy(() =>
  import('../features/statistics/Statistics').then((module) => ({ default: module.Statistics })),
)

export function AppRoutes() {
  return (
    <Routes>
      <Route path="login" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route element={<DeviceWorkspace />}>
            <Route index element={<Dashboard />} />
            <Route path="historico" element={<History />} />
            <Route
              path="estatisticas"
              element={
                <Suspense fallback={<LoadingState />}>
                  <Statistics />
                </Suspense>
              }
            />
          </Route>
          <Route element={<DiagnosticsAccess />}>
            <Route element={<DeviceWorkspace />}>
              <Route path="diagnostico" element={<Diagnostics />} />
            </Route>
          </Route>
          <Route path="auditoria" element={<Audit />} />
        </Route>
      </Route>
    </Routes>
  )
}
