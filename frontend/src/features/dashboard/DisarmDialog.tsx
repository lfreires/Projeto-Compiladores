import { Button } from '../../components/ui/button'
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
import { Unlock } from 'lucide-react'
import { useState } from 'react'

export function DisarmDialog({
  deviceId,
  disabled,
  confirm,
}: {
  deviceId: string
  disabled: boolean
  confirm: () => void
}) {
  const [open, setOpen] = useState(false)
  return (
    <AlertDialog open={open} onOpenChange={setOpen}>
      <AlertDialogTrigger
        render={<Button variant="outline" className="min-h-11 px-4" disabled={disabled} />}
      >
        <Unlock aria-hidden="true" /> Desarmar
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Desarmar a central?</AlertDialogTitle>
          <AlertDialogDescription>
            Você está solicitando o desarme de <strong className="break-all">{deviceId}</strong>. A
            proteção será interrompida se a central aceitar. Aguarde a confirmação do resultado.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel className="min-h-11 px-4">Cancelar</AlertDialogCancel>
          <AlertDialogAction
            className="min-h-11 px-4"
            disabled={disabled}
            onClick={() => {
              setOpen(false)
              confirm()
            }}
          >
            Confirmar desarme
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
