import type { components } from '../api/schema'

type DeviceSelectorProps = {
  devices: components['schemas']['DeviceOverview'][]
  value: string
  onChange: (id: string) => void
}

export function DeviceSelector({ devices, value, onChange }: DeviceSelectorProps) {
  return (
    <label className="flex flex-col gap-2 text-xs font-medium text-muted-foreground">
      Central
      <select
        className="min-h-11 min-w-48 rounded-lg border bg-card px-3 text-sm text-foreground"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {devices.map((device) => (
          <option key={device.id} value={device.id}>
            {device.id}
          </option>
        ))}
      </select>
    </label>
  )
}
