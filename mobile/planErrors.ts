export const NETWORK_ERROR_MESSAGE =
  'Не удалось связаться с сервером. Проверьте подключение к интернету и попробуйте ещё раз.'

export const CLIENT_TIMEOUT_MESSAGE =
  'Ответ занимает слишком много времени. Проверьте соединение и попробуйте ещё раз.'

type ApiErrorResponse = {
  error?: unknown
  request_id?: unknown
}

export type PlanFailure = {
  message: string
  requestId: string | null
}

export class PlanRequestError extends Error {}

export function messageFromPlanException(reason: unknown): string {
  if (reason instanceof Error && reason.name === 'AbortError')
    return CLIENT_TIMEOUT_MESSAGE
  if (reason instanceof PlanRequestError) return reason.message
  return NETWORK_ERROR_MESSAGE
}

export async function planFailureFromResponse(
  response: Response,
): Promise<PlanFailure> {
  const body: ApiErrorResponse = await response.json().catch(() => ({}))
  const code = typeof body.error === 'string' ? body.error : ''
  const requestId = typeof body.request_id === 'string' ? body.request_id : null

  let message: string
  if (response.status === 401) {
    message = 'Сеанс истёк или ключ доступа неверен. Войдите снова.'
  } else if (response.status === 429) {
    message = 'Дневной лимит генераций исчерпан. Попробуйте позже.'
  } else if (code === 'validation_failed_after_retry') {
    message =
      'Не удалось составить корректный план. Измените запрос или попробуйте позже.'
  } else if (response.status === 502) {
    message = 'Не удалось получить ответ от AI. Попробуйте ещё раз позже.'
  } else if (response.status === 503) {
    message = 'AI-сервис временно недоступен. Попробуйте позже.'
  } else if (response.status === 504) {
    message = CLIENT_TIMEOUT_MESSAGE
  } else if (response.status === 422) {
    message =
      'План не прошёл проверку. Измените продукты или параметры и попробуйте ещё раз.'
  } else {
    message = 'Не удалось составить план. Попробуйте ещё раз позже.'
  }

  return { message, requestId }
}
