import admin from '../../../contracts/api/examples/auth/me.admin.json'
import resident from '../../../contracts/api/examples/auth/me.morador.json'
import audit from '../../../contracts/api/examples/auth/audit.list.json'
import blocked from '../../../contracts/api/examples/auth/error.too_many_attempts.json'
import invalid from '../../../contracts/api/examples/auth/error.invalid_credentials.json'
import { ApiError } from './errors'
import type { components } from './schema'

type User = components['schemas']['UserOut']
let user: User | null = null

export function fixtureMe(): User {
  if (!user) throw new ApiError(401, 'não autenticado')
  return { ...user }
}
export function fixtureLogin(username: string, password: string): User {
  if (new URLSearchParams(window.location.search).get('login') === 'blocked')
    throw new ApiError(429, blocked.detail, null, blocked.retry_after_s)
  if (password === 'errada') throw new ApiError(401, invalid.detail)
  user = username.toLowerCase() === 'bruno' ? resident : admin
  return { ...user }
}
export function fixtureLogout() {
  user = null
}
export function fixtureAudit(limit: number): components['schemas']['AuditOut'][] {
  if (fixtureMe().role !== 'admin') throw new ApiError(403, 'Sem permissão.')
  return structuredClone(audit.slice(0, limit))
}
export function fixtureDisarmPassword(password: string) {
  if (new URLSearchParams(window.location.search).get('disarm') === 'blocked')
    throw new ApiError(429, blocked.detail, null, blocked.retry_after_s)
  if (password === 'errada') throw new ApiError(403, 'Senha incorreta.')
}
