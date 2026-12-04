const zones: Record<number, { name: string; sensors: readonly [string, string] }> = {
  1: { name: 'Presença + Óptico', sensors: ['Presença', 'Óptico'] },
  2: { name: 'Porta + Ultrassom', sensors: ['Porta (reed)', 'Ultrassom'] },
  3: { name: 'Vibração + Pressão', sensors: ['Vibração', 'Pressão'] },
  4: { name: 'Som + Toque', sensors: ['Som', 'Toque'] },
}
export const zoneInfo = (zone: number) =>
  zones[zone] ?? { name: `Zona ${zone}`, sensors: ['Sensor A', 'Sensor B'] as const }
