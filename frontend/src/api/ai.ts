import { ApiError, getToken, triggerUnauthorized } from './request'
import type { ChatMessage, ChatStreamEvent } from './types'

const STREAM_URL = '/api/ai/chat/stream'

/** AI 流式对话：onEvent 每收到一条 SSE 事件回调一次 */
export const chatStreamApi = async (
  messages: ChatMessage[],
  onEvent: (event: ChatStreamEvent) => void,
): Promise<void> => {
  const token = getToken()
  const res = await fetch(STREAM_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
      // EventSource 带不了自定义头，这里用 fetch 手动携带 JWT
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ messages }),
  })

  if (res.status === 401) {
    triggerUnauthorized()
    throw new ApiError('登录已失效，请重新登录', 401)
  }
  if (!res.ok || !res.body) {
    const payload = (await res.json().catch(() => null)) as { message?: string } | null
    throw new ApiError(payload?.message || '流式接口请求失败', res.status)
  }

  const contentType = res.headers.get('content-type') || ''
  // 若被全局异常收成普通 JSON，就不能按 SSE 去拆
  if (!contentType.includes('text/event-stream')) {
    const payload = (await res.json().catch(() => null)) as { message?: string } | null
    throw new ApiError(payload?.message || '流式接口返回异常', res.status)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  // TCP 可能把一条 SSE 帧拆开送达，先攒在 buffer 里
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      // HTTP 流结束不等于 Agent 已完成，必须收到业务结束事件
      if (done) {
        throw new ApiError('响应中断，未收到结束事件，请核对结果后重试', 0)
      }
      buffer += decoder.decode(value, { stream: true })

      const frames = buffer.split('\n\n')
      buffer = frames.pop() || ''
      for (const frame of frames) {
        const raw = frame
          .split('\n')
          .map((line) => line.trim())
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trim())
          .join('\n')
        if (!raw) continue
        const event = JSON.parse(raw) as ChatStreamEvent
        onEvent(event)
        // error 已由页面回调提示，不再把它误报为断流
        if (event.type === 'done' || event.type === 'error') return
      }
    }
  } finally {
    // 收到结束事件、读取失败或回调异常时均释放读取器
    try {
      await reader.cancel()
    } finally {
      reader.releaseLock()
    }
  }
}
