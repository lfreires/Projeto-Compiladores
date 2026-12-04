import { useRef, useState, useSyncExternalStore, type FormEvent } from 'react'
import { Navigate, useSearchParams } from 'react-router'
import { Shield, LogIn } from 'lucide-react'
import { useLogin, useMe } from '../../api/queries'
import { USE_FIXTURES } from '../../api/client'
import { sessionRevoked, subscribeSession } from '../../api/session'
import { loginErrorMessage, safeNext } from '../../lib/auth'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import { ThemeToggle } from '../../components/ThemeToggle'
import { LoadingState } from '../../components/LoadingState'

export function Login() {
  const [params] = useSearchParams()
  const revoked = useSyncExternalStore(subscribeSession, sessionRevoked, sessionRevoked)
  const me = useMe()
  const enter = useLogin()
  const password = useRef<HTMLInputElement>(null)
  const submitting = useRef(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [destination, setDestination] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current) return
    const form = event.currentTarget
    const username = (form.elements.namedItem('username') as HTMLInputElement).value.trim()
    let secret = password.current?.value ?? ''
    if (!username || !secret) return
    submitting.current = true
    setPending(true)
    setError(null)
    if (password.current) password.current.value = ''
    try {
      const result = enter(username, secret)
      secret = ''
      await result
      setDestination(safeNext(params.get('next')))
    } catch (failure) {
      setError(loginErrorMessage(failure))
    } finally {
      submitting.current = false
      setPending(false)
    }
  }

  if (destination) return <Navigate replace to={destination} />
  if (!revoked && me.isSuccess) return <Navigate replace to="/" />
  if (!revoked && (me.isPending || me.isFetching))
    return (
      <div className="mx-auto max-w-xl p-6">
        <LoadingState />
      </div>
    )
  return (
    <main className="flex min-h-svh flex-col px-4 py-6 sm:px-8">
      <div className="flex justify-end">
        <ThemeToggle />
      </div>
      <div className="m-auto w-full max-w-md py-8">
        <div className="mb-7 flex items-center gap-3">
          <span className="flex size-12 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <Shield aria-hidden="true" />
          </span>
          <div>
            <p className="text-xl font-semibold tracking-tight">Newton</p>
            <p className="text-sm text-muted-foreground">Monitoramento perimétrico</p>
          </div>
        </div>
        <section className="panel space-y-6" aria-labelledby="login-title">
          <div className="space-y-2">
            <h1 id="login-title" className="text-2xl font-semibold">
              Entre no painel
            </h1>
            <p className="text-sm text-muted-foreground">
              Use sua conta para acompanhar a central e solicitar comandos.
            </p>
          </div>
          {USE_FIXTURES && (
            <p className="rounded-lg border p-3 text-sm text-muted-foreground">
              Modo de demonstração · dados simulados
            </p>
          )}
          <form onSubmit={(event) => void submit(event)} className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="username">Usuário</Label>
              <Input
                id="username"
                name="username"
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                required
                disabled={pending}
                className="min-h-11"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Senha</Label>
              <Input
                ref={password}
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                disabled={pending}
                className="min-h-11"
                aria-describedby={error ? 'login-error' : undefined}
              />
            </div>
            {error && (
              <p id="login-error" role="alert" className="text-sm text-alarm">
                {error}
              </p>
            )}
            <Button type="submit" disabled={pending} className="min-h-11 w-full">
              <LogIn aria-hidden="true" />
              {pending ? 'Entrando…' : 'Entrar'}
            </Button>
          </form>
        </section>
      </div>
      <p className="text-center text-xs text-muted-foreground">Newton · Sistema perimétrico</p>
    </main>
  )
}
