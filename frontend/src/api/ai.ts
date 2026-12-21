import { http } from './request'
import type { ChatMessage } from './types'

/** AI 对话，messages 为完整的历史消息，system 提示词由后端拼接；Agent 可能多轮调工具，超时放宽到 90 秒 */
export const chatApi = (messages: ChatMessage[]): Promise<ChatMessage> =>
  http.post<ChatMessage>('/ai/chat', { messages }, { timeout: 90000 })
