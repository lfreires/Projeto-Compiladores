import { Route, Routes } from 'react-router'
import { AppShell } from './AppShell'
import { ProtectedRoute } from './ProtectedRoute'
import { DeviceWorkspace } from './DeviceWorkspace'
import { Login } from '../features/auth/Login'
import { Dashboard } from '../features/dashboard/Dashboard'
import { lazy, Suspense } from 'react'
import { LoadingState } from '../components/LoadingState'
import { DiagnosticsAccess } from './DiagnosticsAccess'

const History = lazy(() =>
  import('../features/history/History').then((module) => ({ default: module.History })),
)
const Audit = lazy(() =>
  import('../features/audit/Audit').then((module) => ({ default: module.Audit })),
)
const Diagnostics = lazy(() =>
  import('../features/diagnostics/Diagnostics').then((module) => ({ default: module.Diagnostics })),
)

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
            <Route
              path="historico"
              element={
                <Suspense fallback={<LoadingState />}>
                  <History />
                </Suspense>
              }
            />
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
              <Route
                path="diagnostico"
                element={
                  <Suspense fallback={<LoadingState />}>
                    <Diagnostics />
                  </Suspense>
                }
              />
            </Route>
          </Route>
          <Route
            path="auditoria"
            element={
              <Suspense fallback={<LoadingState />}>
                <Audit />
              </Suspense>
            }
          />
        </Route>
      </Route>
    </Routes>
  )
}
