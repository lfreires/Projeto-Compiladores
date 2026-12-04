import type { QueryClient } from '@tanstack/react-query'

let revoked = false
let generation = 0
const listeners = new Set<() => void>()

export const sessionRevoked = () => revoked
export const sessionGeneration = () => generation
export function subscribeSession(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}
export function expireSession(expectedGeneration = generation) {
  if (expectedGeneration !== generation || revoked) return
  revoked = true
  generation += 1
  listeners.forEach((listener) => listener())
}
export function resumeSession() {
  generation += 1
  revoked = false
  listeners.forEach((listener) => listener())
}
export function bindSessionCache(client: QueryClient) {
  return subscribeSession(() => {
    if (revoked) client.clear()
  })
}
