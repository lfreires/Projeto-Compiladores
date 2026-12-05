export function ZoneFilter({
  value,
  onChange,
}: {
  value: number | null | undefined
  onChange: (zone: number | undefined) => void
}) {
  return (
    <label className="grid gap-2 text-sm font-medium">
      Zona
      <select
        className="min-h-11 rounded-lg border bg-card px-3"
        value={value ?? ''}
        onChange={(event) => onChange(event.target.value ? Number(event.target.value) : undefined)}
      >
        <option value="">Todas as zonas</option>
        {[1, 2, 3, 4].map((zone) => (
          <option key={zone} value={zone}>
            Zona {zone}
          </option>
        ))}
      </select>
    </label>
  )
}
