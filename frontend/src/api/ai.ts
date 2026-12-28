import { ApiError, getToken, http, triggerUnauthorized } from './request'
import type {
  ChatStreamEvent,
  ConversationInfo,
  ConversationMessage,
  PageResult,
  ReservationFormSubmitPayload,
  ReservationFormSubmitResponse,
} from './types'

const STREAM_URL = '/api/ai/chat/stream'

/** 流式对话的可选参数 */
export interface ChatStreamOptions {
  conversationId?: number | null
  sourceFormId?: number | null
  /** 重试失败回复时不再让后端重复保存用户消息 */
  retry?: boolean
  /** 重试时指向原失败助手消息，后端会清理该失败记录 */
  retryMessageId?: number | null
}

/** AI 流式对话：服务端按会话保存历史，onEvent 每收到一条 SSE 事件回调一次 */
export const chatStreamApi = async (
  content: string,
  onEvent: (event: ChatStreamEvent) => void,
  options: ChatStreamOptions = {},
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
    body: JSON.stringify({
      content,
      ...(options.conversationId ? { conversation_id: options.conversationId } : {}),
      ...(options.sourceFormId ? { source_form_id: options.sourceFormId } : {}),
      ...(options.retry ? { retry: true } : {}),
      ...(options.retryMessageId ? { retry_message_id: options.retryMessageId } : {}),
    }),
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

/** 获取当前用户的会话列表 */
export const getConversationListApi = (
  page = 1,
  pageSize = 50,
): Promise<PageResult<ConversationInfo>> =>
  http.get<PageResult<ConversationInfo>>('/ai/conversations', {
    page,
    page_size: pageSize,
  })

/** 获取某个会话的全部消息 */
export const getConversationMessagesApi = (
  conversationId: number,
): Promise<ConversationMessage[]> =>
  http.get<ConversationMessage[]>(`/ai/conversations/${conversationId}/messages`)

/** 删除会话及其消息 */
export const deleteConversationApi = (conversationId: number): Promise<null> =>
  http.delete<null>(`/ai/conversations/${conversationId}`)

/** 确认预约卡片并提交预约，仅本人可操作且只能提交一次 */
export const submitReservationFormApi = (
  formId: number,
  payload: ReservationFormSubmitPayload,
): Promise<ReservationFormSubmitResponse> =>
  http.post<ReservationFormSubmitResponse>(`/ai/reservation-forms/${formId}/submit`, payload)
