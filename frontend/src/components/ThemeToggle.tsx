import { useState } from 'react'
import { Moon, Sun } from 'lucide-react'
import { Button } from './ui/button'
export function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))
  function toggle() {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    try {
      localStorage.setItem('theme', next ? 'dark' : 'light')
    } catch (error) {
      console.warn('Não foi possível salvar o tema.', error)
    }
  }
  const Icon = dark ? Sun : Moon
  return (
    <Button
      variant="outline"
      size="icon"
      aria-label={dark ? 'Ativar tema claro' : 'Ativar tema escuro'}
      onClick={toggle}
      className="min-h-11 min-w-11"
    >
      <Icon size={18} aria-hidden="true" />
    </Button>
  )
}
