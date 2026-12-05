import { Input } from './ui/input'
import { Label } from './ui/label'
import { apiDate, localDateInput, type Period } from '../lib/period'

export type RangeSelection = { period: Period; start?: string; end?: string }
export function PeriodFields({
  value,
  onChange,
  allowAll = false,
}: {
  value: RangeSelection
  onChange: (value: RangeSelection) => void
  allowAll?: boolean
}) {
  return (
    <>
      <label className="grid gap-2 text-sm font-medium">
        Período
        <select
          className="min-h-11 rounded-lg border bg-card px-3"
          value={value.period}
          onChange={(event) => onChange({ period: event.target.value as Period })}
        >
          {allowAll && <option value="all">Todo o histórico</option>}
          <option value="24h">24 h</option>
          <option value="7d">7 dias</option>
          <option value="30d">30 dias</option>
          <option value="custom">Intervalo livre</option>
        </select>
      </label>
      {value.period === 'custom' && (
        <>
          <div className="space-y-2">
            <Label htmlFor="range-start">Início</Label>
            <Input
              id="range-start"
              type="datetime-local"
              className="min-h-11"
              value={localDateInput(value.start)}
              onChange={(event) => onChange({ ...value, start: apiDate(event.target.value) })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="range-end">Fim</Label>
            <Input
              id="range-end"
              type="datetime-local"
              className="min-h-11"
              value={localDateInput(value.end)}
              onChange={(event) => onChange({ ...value, end: apiDate(event.target.value) })}
            />
          </div>
          <p className="text-xs text-muted-foreground sm:col-span-2 lg:col-span-4">
            Início e fim no fuso deste navegador ({Intl.DateTimeFormat().resolvedOptions().timeZone}
            ).
          </p>
        </>
      )}
    </>
  )
}
