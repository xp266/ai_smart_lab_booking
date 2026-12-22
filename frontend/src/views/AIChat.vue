<template>
  <div class="ai-chat-page">
    <el-card class="ai-chat-card">
      <template #header>
        <span class="page-title">AI 智能助手</span>
      </template>

      <div ref="listRef" class="message-list">
        <div
          v-for="(item, index) in messages"
          :key="index"
          class="message-row"
          :class="item.role === 'user' ? 'message-row-user' : ''"
        >
          <div class="message-bubble" :class="item.role === 'user' ? 'message-bubble-user' : ''">
            <template v-if="item.role === 'assistant'">
              <div v-if="item.status" class="message-status">{{ item.status }}</div>
              <div v-if="item.steps && item.steps.length" class="message-steps">
                <div v-for="(step, i) in item.steps" :key="i">· {{ step }}</div>
              </div>
            </template>
            <div class="message-content" v-html="parseMarkdown(item.content)"></div>
          </div>
        </div>
      </div>

      <div class="input-bar">
        <el-input
          v-model="input"
          type="textarea"
          :rows="2"
          resize="none"
          placeholder="问问实验室怎么预约、开放时间...（Enter 发送，Shift+Enter 换行）"
          @keydown.enter.exact.prevent="handleSend"
          @keydown.enter.shift.stop
        />
        <el-button type="primary" :loading="loading" @click="handleSend">发送</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { nextTick, reactive, ref } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { ElMessage } from 'element-plus'

import { chatStreamApi } from '@/api/ai'
import type { ChatMessage } from '@/api/types'

/** 页面上展示的消息，status/steps 只用于展示过程，不会作为历史发给后端 */
interface ChatUiMessage extends ChatMessage {
  status?: string
  steps?: string[]
}

const messages = ref<ChatUiMessage[]>([
  {
    role: 'assistant',
    content:
      '你好，我是实验室预约助手。可以问我预约规则、开放时间、安全规范，也可以说「帮我预约明天下午的实验室」，确认后我会帮你提交。',
  },
])
const input = ref('')
const loading = ref(false)
const listRef = ref<HTMLElement>()

const scrollToBottom = (): void => {
  void nextTick(() => {
    const elem = listRef.value
    if (elem) elem.scrollTop = elem.scrollHeight
  })
}

const handleSend = async (): Promise<void> => {
  const text = input.value.trim()
  if (!text || loading.value) return

  messages.value.push({ role: 'user', content: text })
  input.value = ''
  loading.value = true

  // 必须用 reactive：普通对象 push 后再改字段，视图可能不更新
  const assistant = reactive<ChatUiMessage>({
    role: 'assistant',
    content: '',
    status: '正在思考…',
    steps: [],
  })
  messages.value.push(assistant)
  scrollToBottom()

  // 只传 role/content，去掉刚插入的空助手以及 status、steps 这类界面字段
  const history = messages.value
    .slice(0, -1)
    .filter((item) => item.content.trim() !== '')
    .map(({ role, content }) => ({ role, content }))

  try {
    await chatStreamApi(history, (evt) => {
      if (evt.type === 'status') {
        assistant.status = evt.message || '正在思考…'
      } else if (evt.type === 'tool_start') {
        const label = evt.label || evt.name || '工具'
        assistant.status = `正在${label}…`
        assistant.steps = [...(assistant.steps ?? []), `开始：${label}`]
      } else if (evt.type === 'tool_end') {
        const label = evt.label || evt.name || '工具'
        assistant.status = `${label}完成`
        assistant.steps = [...(assistant.steps ?? []), `完成：${label}`]
      } else if (evt.type === 'token') {
        assistant.content += evt.content || ''
        assistant.status = ''
      } else if (evt.type === 'done') {
        assistant.status = ''
      } else if (evt.type === 'error') {
        assistant.status = ''
        if (!assistant.content) {
          assistant.content = evt.message || '请求失败'
        }
        ElMessage.error(evt.message || '请求失败')
      }
      scrollToBottom()
    })
  } catch (error) {
    assistant.status = ''
    const message = error instanceof Error ? error.message : '网络异常'
    if (!assistant.content) {
      assistant.content = message
    }
    ElMessage.error(message)
  } finally {
    loading.value = false
    assistant.status = ''
    scrollToBottom()
  }
}

// 把 markdown 转成 HTML，再用 DOMPurify 清理，防止 XSS
marked.setOptions({ breaks: true })
const parseMarkdown = (text: string): string => {
  if (!text) return ''
  const rawHtml = marked.parse(text, { async: false })
  return DOMPurify.sanitize(rawHtml)
}
</script>

<style scoped>
.page-title {
  font-size: 16px;
  font-weight: bold;
}

/* 减去布局顶栏 60px 和 el-main 上下各 20px 的内边距，让卡片刚好占满可视区，避免整页滚动 */
.ai-chat-page {
  height: calc(100vh - 100px);
}

.ai-chat-card {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.ai-chat-card :deep(.el-card__header) {
  flex-shrink: 0;
}

.ai-chat-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.message-list {
  flex: 1;
  min-height: 0;
  box-sizing: border-box;
  overflow-y: auto;
  padding: 8px 4px;
  background-color: #fafafa;
  border-radius: 6px;
}

.message-row {
  display: flex;
  justify-content: flex-start;
  margin-bottom: 12px;
}

.message-row-user {
  justify-content: flex-end;
}

.message-bubble {
  max-width: 70%;
  padding: 10px 12px;
  border-radius: 8px;
  background-color: #ffffff;
  color: #333333;
  line-height: 1.6;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
  word-break: break-word;
}

.message-bubble-user {
  background-color: #409eff;
  color: #ffffff;
}

.message-status {
  margin-bottom: 6px;
  font-size: 12px;
  color: #909399;
}

.message-steps {
  margin-bottom: 8px;
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
}

/* v-html 内容不走 scoped 选择器，用 :deep 让 markdown 段落间距生效 */
.message-bubble :deep(p) {
  margin: 0 0 8px;
}

.message-bubble :deep(p:last-child) {
  margin-bottom: 0;
}

.message-bubble :deep(ul),
.message-bubble :deep(ol) {
  margin: 0 0 8px;
  padding-left: 20px;
}

.message-bubble :deep(pre) {
  margin: 0 0 8px;
  padding: 8px;
  overflow-x: auto;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.message-bubble :deep(code) {
  font-family: Consolas, Monaco, monospace;
}

.input-bar {
  flex-shrink: 0;
  margin-top: 12px;
  display: flex;
  gap: 8px;
  align-items: flex-end;
}
</style>
