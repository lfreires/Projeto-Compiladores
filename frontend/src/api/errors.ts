export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    public readonly pendingCmdId: string | null = null,
    public readonly retryAfterS: number | null = null,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}
