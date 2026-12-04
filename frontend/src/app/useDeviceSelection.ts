import { useOutletContext } from 'react-router'
import type { components } from '../api/schema'

export type DeviceSelection = {
  deviceId: string
  devices: components['schemas']['DeviceOverview'][]
  onDeviceChange: (id: string) => void
}

export function useDeviceSelection() {
  return useOutletContext<DeviceSelection>()
}
