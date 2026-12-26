import type { HistoryResponse, ImportResponse, StreamEvent } from './types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

function errorDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item?.msg ?? '请求参数无效').join('；')
  }
  if (detail && typeof detail === 'object' && 'message' in detail)
    return String(detail.message)
  return '请求失败，请稍后重试'
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, init)
  } catch (error) {
    if (init?.signal?.aborted) throw error
    throw new Error('无法连接后端，请确认知识库服务已启动')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(
      body?.detail
        ? errorDetail(body.detail)
        : `请求失败（HTTP ${response.status}）`,
    )
  }
  return response
}

export async function getHistory(
  sessionId: string,
  offset = 0,
): Promise<HistoryResponse> {
  const response = await request(
    `/api/chat/history/${encodeURIComponent(sessionId)}?limit=50&offset=${offset}`,
  )
  return response.json()
}

export async function importDocument(file: File): Promise<ImportResponse> {
  const form = new FormData()
  form.append('file', file)
  const response = await request('/api/knowledge/import', {
    method: 'POST',
    body: form,
  })
  return response.json()
}

function parseEvent(frame: string): StreamEvent | null {
  let event = ''
  const data: string[] = []
  for (const line of frame.split(/\r?\n/)) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''))
  }
  if (
    !data.length ||
    ![
      'status',
      'delta',
      'references',
      'clarification',
      'done',
      'error',
    ].includes(event)
  )
    return null
  return { event, data: JSON.parse(data.join('\n')) } as StreamEvent
}

export async function* streamChat(
  path: '/api/chat/stream' | '/api/chat/confirm',
  body: object,
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const response = await request(path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify(body),
    signal,
  })
  if (
    !response.body ||
    !response.headers.get('content-type')?.includes('text/event-stream')
  ) {
    throw new Error('后端未返回有效的流式响应')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += done
        ? decoder.decode()
        : decoder.decode(value, { stream: true })
      let separator: RegExpExecArray | null
      while ((separator = /\r?\n\r?\n/.exec(buffer))) {
        const event = parseEvent(buffer.slice(0, separator.index))
        buffer = buffer.slice(separator.index + separator[0].length)
        if (event) yield event
      }
      if (done) {
        const event = parseEvent(buffer)
        if (event) yield event
        break
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined)
    reader.releaseLock()
  }
}
