import { Unlock } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '../../components/ui/alert-dialog'
import { commandErrorMessage } from '../../lib/commands'

export function DisarmDialog({
  deviceId,
  disabled,
  pending,
  retry,
  error,
  clearError,
  confirm,
}: {
  deviceId: string
  disabled: boolean
  pending: boolean
  retry: boolean
  error: Error | null
  clearError: () => void
  confirm: (password: string) => Promise<boolean>
}) {
  const [open, setOpen] = useState(false)
  const password = useRef<HTMLInputElement>(null)
  const sending = useRef(false)
  function changeOpen(value: boolean) {
    if (pending) return
    if (password.current) password.current.value = ''
    clearError()
    setOpen(value)
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (sending.current || disabled || !password.current?.value) return
    sending.current = true
    const secret = password.current.value
    password.current.value = ''
    try {
      if (await confirm(secret)) {
        clearError()
        setOpen(false)
      }
    } finally {
      sending.current = false
    }
  }
  return (
    <AlertDialog open={open} onOpenChange={changeOpen}>
      <AlertDialogTrigger
        render={<Button variant="outline" className="min-h-11 px-4" disabled={disabled} />}
      >
        <Unlock aria-hidden="true" />
        {retry ? 'Reenviar o mesmo desarme' : 'Desarmar'}
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Desarmar a central?</AlertDialogTitle>
          <AlertDialogDescription>
            Você está solicitando o desarme de <strong className="break-all">{deviceId}</strong>. A
            proteção será interrompida se a central aceitar. Aguarde a confirmação do resultado.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <form onSubmit={(event) => void submit(event)} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="disarm-password">Sua senha</Label>
            <Input
              ref={password}
              id="disarm-password"
              type="password"
              autoComplete="current-password"
              required
              disabled={pending}
              className="min-h-11"
              aria-describedby={error ? 'disarm-error' : undefined}
            />
          </div>
          {error && (
            <p id="disarm-error" role="alert" className="text-sm text-alarm">
              {commandErrorMessage(error)}
            </p>
          )}
          {retry && (
            <p className="text-sm text-muted-foreground">
              Informe a senha de novo. O reenvio mantém o identificador do pedido anterior.
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel className="min-h-11 px-4" disabled={pending}>
              Cancelar
            </AlertDialogCancel>
            <AlertDialogAction type="submit" className="min-h-11 px-4" disabled={disabled}>
              {pending ? 'Enviando…' : retry ? 'Reenviar desarme' : 'Confirmar desarme'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </form>
      </AlertDialogContent>
    </AlertDialog>
  )
}
