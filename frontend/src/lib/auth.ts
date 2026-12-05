import { ApiError } from '../api/errors'

export function safeNext(value: string | null): string {
  if (
    !value ||
    !value.startsWith('/') ||
    value.startsWith('//') ||
    /[\\\s]/.test(value) ||
    [...value].some((character) => character.charCodeAt(0) < 32)
  )
    return '/'
  try {
    const url = new URL(value, 'https://painel.invalid')
    if (url.origin !== 'https://painel.invalid' || url.pathname === '/login') return '/'
    return `${url.pathname}${url.search}${url.hash}`
  } catch {
    return '/'
  }
}
export function loginPath(path: string) {
  return `/login?${new URLSearchParams({ next: safeNext(path) })}`
}
export function waitMessage(seconds: number | null) {
  const minutes = Math.max(1, Math.ceil((seconds ?? 60) / 60))
  return `Muitas tentativas. Aguarde ${minutes} ${minutes === 1 ? 'minuto' : 'minutos'} para tentar de novo.`
}
export function loginErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Usuário ou senha inválidos.'
    if (error.status === 429) return waitMessage(error.retryAfterS)
    if (error.status === 422) return 'Confira o usuário e a senha informados.'
  }
  return 'Não foi possível entrar. Confira sua conexão e tente novamente.'
}
