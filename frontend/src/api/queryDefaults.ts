import { ApiError } from './errors'

export const queryDefaults = {
  retry: (count: number, error: Error) =>
    !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 1,
  staleTime: 5_000,
}
