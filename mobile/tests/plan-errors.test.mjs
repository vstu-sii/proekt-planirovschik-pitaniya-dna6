import assert from 'node:assert/strict'
import test from 'node:test'

import {
  CLIENT_TIMEOUT_MESSAGE,
  NETWORK_ERROR_MESSAGE,
  messageFromPlanException,
  planFailureFromResponse,
  PlanRequestError,
} from '../planErrors.ts'

for (const [status, code, expected] of [
  [429, 'rate_limited', 'Дневной лимит генераций исчерпан. Попробуйте позже.'],
  [
    502,
    'provider_error',
    'Не удалось получить ответ от AI. Попробуйте ещё раз позже.',
  ],
  [
    502,
    'validation_failed_after_retry',
    'Не удалось составить корректный план. Измените запрос или попробуйте позже.',
  ],
  [
    503,
    'service_unavailable',
    'AI-сервис временно недоступен. Попробуйте позже.',
  ],
  [504, 'timeout', CLIENT_TIMEOUT_MESSAGE],
]) {
  test(`HTTP ${status} ${code} gives a safe message and request ID`, async () => {
    const response = new Response(
      JSON.stringify({
        error: code,
        message: 'internal host and stack trace must stay hidden',
        details: { secret: 'hidden' },
        request_id: 'test-request-id',
      }),
      { status },
    )
    assert.deepEqual(await planFailureFromResponse(response), {
      message: expected,
      requestId: 'test-request-id',
    })
  })
}

test('non-JSON error body stays safe', async () => {
  const result = await planFailureFromResponse(
    new Response('<html>proxy failure</html>', { status: 502 }),
  )
  assert.equal(
    result.message,
    'Не удалось получить ответ от AI. Попробуйте ещё раз позже.',
  )
  assert.equal(result.requestId, null)
})

test('network and client timeout end with distinct safe messages', () => {
  assert.equal(
    messageFromPlanException(new TypeError('secret URL')),
    NETWORK_ERROR_MESSAGE,
  )
  assert.equal(
    messageFromPlanException(
      Object.assign(new Error(), { name: 'AbortError' }),
    ),
    CLIENT_TIMEOUT_MESSAGE,
  )
  assert.equal(
    messageFromPlanException(new PlanRequestError('Попробуйте позже')),
    'Попробуйте позже',
  )
})
