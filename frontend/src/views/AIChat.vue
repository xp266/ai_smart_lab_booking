<template>
  <div class="ai-chat-page">
    <el-card class="ai-chat-card">
      <template #header>
        <div class="chat-header">
          <span class="page-title">AI 智能助手</span>
          <div class="chat-actions">
            <el-button :icon="showHistory ? Fold : Expand" @click="showHistory = !showHistory">
              {{ showHistory ? '收起历史' : '历史会话' }}
            </el-button>
            <el-button type="primary" :icon="Plus" @click="handleNewConversation"
              >新建对话</el-button
            >
          </div>
        </div>
      </template>

      <div class="chat-body">
        <aside v-show="showHistory" class="conversation-panel">
          <div class="conversation-title">历史会话</div>
          <div v-loading="conversationLoading" class="conversation-list">
            <div v-if="!conversationLoading && conversations.length === 0" class="empty-tip">
              暂无历史会话
            </div>
            <div
              v-for="item in conversations"
              :key="item.id"
              class="conversation-item"
              :class="item.id === currentConversationId ? 'conversation-item-active' : ''"
              @click="handleSelectConversation(item)"
            >
              <div class="conversation-item-main">
                <div class="conversation-item-title">{{ item.title }}</div>
                <div class="conversation-item-meta">{{ item.last_message_time ?? '刚刚' }}</div>
              </div>
              <el-button
                class="conversation-delete"
                type="danger"
                text
                :icon="Delete"
                :disabled="loading"
                @click.stop="handleDeleteConversation(item)"
              />
            </div>
          </div>
        </aside>

        <section class="chat-main">
          <div ref="listRef" class="message-list">
            <div
              v-for="(item, index) in messages"
              :key="index"
              class="message-row"
              :class="item.role === 'user' ? 'message-row-user' : ''"
            >
              <div
                class="message-bubble"
                :class="item.role === 'user' ? 'message-bubble-user' : ''"
              >
                <template v-if="item.role === 'assistant'">
                  <div v-if="item.statusText" class="message-status">{{ item.statusText }}</div>
                  <div v-if="item.steps && item.steps.length" class="message-steps">
                    <div v-for="(step, i) in item.steps" :key="i">· {{ step }}</div>
                  </div>
                  <div v-if="item.failed" class="message-error">
                    {{ item.errorMessage || '本次回复失败' }}
                  </div>
                </template>
                <div class="message-content" v-html="renderMarkdown(item.content)"></div>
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
              :disabled="loading"
              @keydown.enter.exact.prevent="handleSend"
              @keydown.enter.shift.stop
            />
            <el-button class="send-button" type="primary" :loading="loading" @click="handleSend">
              发送
            </el-button>
          </div>
        </section>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Expand, Fold, Plus } from '@element-plus/icons-vue'

import {
  chatStreamApi,
  deleteConversationApi,
  getConversationListApi,
  getConversationMessagesApi,
} from '@/api/ai'
import { showApiError } from '@/api/request'
import type { ConversationInfo, ConversationMessage, ToolCallDetail } from '@/api/types'
import { renderMarkdown } from '@/utils/markdown'

/** 页面上展示的消息，statusText/steps 只用于展示过程，不会发给后端 */
interface ChatUiMessage {
  role: 'user' | 'assistant'
  content: string
  statusText?: string
  steps?: string[]
  failed?: boolean
  errorMessage?: string
}

const WELCOME_CONTENT =
  '你好，我是实验室预约助手。可以问我预约规则、开放时间、安全规范，也可以说「帮我预约明天下午的实验室」，确认后我会帮你提交。'

const conversations = ref<ConversationInfo[]>([])
const conversationLoading = ref(false)
/** 历史会话栏默认隐藏，点击右上角按钮展开 */
const showHistory = ref(false)
const currentConversationId = ref<number | null>(null)
const messages = ref<ChatUiMessage[]>([])
const input = ref('')
const loading = ref(false)
const listRef = ref<HTMLElement>()

const scrollToBottom = (): void => {
  void nextTick(() => {
    const elem = listRef.value
    if (elem) elem.scrollTop = elem.scrollHeight
  })
}

/** 空会话展示欢迎语，有历史时按数据库消息回放 */
const resetMessages = (): void => {
  messages.value = [{ role: 'assistant', content: WELCOME_CONTENT }]
}

const formatToolSteps = (toolCalls: ToolCallDetail[] | null | undefined): string[] => {
  if (!toolCalls || toolCalls.length === 0) return []
  return toolCalls.map((item) => `调用：${item.label || item.name}`)
}

const loadConversations = async (): Promise<void> => {
  conversationLoading.value = true
  try {
    const result = await getConversationListApi(1, 100)
    conversations.value = result.list
  } catch (error) {
    showApiError(error)
  } finally {
    conversationLoading.value = false
  }
}

const loadConversationMessages = async (conversationId: number): Promise<void> => {
  try {
    const rows = await getConversationMessagesApi(conversationId)
    messages.value = rows.map((item: ConversationMessage) => ({
      role: item.role,
      content: item.content,
      steps: item.role === 'assistant' ? formatToolSteps(item.tool_calls) : undefined,
      failed: item.role === 'assistant' && item.status !== 1,
      errorMessage:
        item.status === 2
          ? item.error_message || '本次回复失败'
          : item.status === 3
            ? '本次回复已中断'
            : undefined,
    }))
    scrollToBottom()
  } catch (error) {
    showApiError(error)
  }
}

const handleSelectConversation = async (item: ConversationInfo): Promise<void> => {
  if (loading.value || item.id === currentConversationId.value) return
  currentConversationId.value = item.id
  await loadConversationMessages(item.id)
}

const handleNewConversation = (): void => {
  if (loading.value) return
  currentConversationId.value = null
  resetMessages()
}

const handleDeleteConversation = async (item: ConversationInfo): Promise<void> => {
  if (loading.value) return
  try {
    await ElMessageBox.confirm(`确认删除会话「${item.title}」？`, '删除会话', {
      type: 'warning',
      confirmButtonText: '确定',
      cancelButtonText: '取消',
    })
  } catch {
    // 用户点了取消
    return
  }

  try {
    await deleteConversationApi(item.id)
    ElMessage.success('删除会话成功')
    if (item.id === currentConversationId.value) {
      currentConversationId.value = null
      resetMessages()
    }
    await loadConversations()
  } catch (error) {
    showApiError(error)
  }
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
    statusText: '正在思考…',
    steps: [],
  })
  messages.value.push(assistant)
  scrollToBottom()

  try {
    await chatStreamApi(
      text,
      (evt) => {
        if (evt.type === 'meta') {
          currentConversationId.value = evt.conversation_id
        } else if (evt.type === 'status') {
          assistant.statusText = evt.message || '正在思考…'
        } else if (evt.type === 'tool_start') {
          const label = evt.label || evt.name || '工具'
          assistant.statusText = `正在${label}…`
          assistant.steps = [...(assistant.steps ?? []), `开始：${label}`]
        } else if (evt.type === 'tool_end') {
          const label = evt.label || evt.name || '工具'
          assistant.statusText = `${label}完成`
          assistant.steps = [...(assistant.steps ?? []), `完成：${label}`]
        } else if (evt.type === 'token') {
          assistant.content += evt.content || ''
          assistant.statusText = ''
        } else if (evt.type === 'done') {
          assistant.statusText = ''
        } else if (evt.type === 'error') {
          assistant.statusText = ''
          assistant.failed = true
          assistant.errorMessage = evt.message || '请求失败'
          if (!assistant.content) {
            assistant.content = evt.message || '请求失败'
          }
          ElMessage.error(evt.message || '请求失败')
        }
        scrollToBottom()
      },
      currentConversationId.value,
    )
  } catch (error) {
    assistant.statusText = ''
    assistant.failed = true
    const message = error instanceof Error ? error.message : '网络异常'
    assistant.errorMessage = message
    if (!assistant.content) {
      assistant.content = message
    }
    ElMessage.error(message)
  } finally {
    loading.value = false
    assistant.statusText = ''
    scrollToBottom()
    // 刷新会话列表，新会话出现在最前，标题与消息数同步更新
    void loadConversations()
  }
}

onMounted(async () => {
  resetMessages()
  await loadConversations()
})
</script>

<style scoped>
.page-title {
  font-size: 16px;
  font-weight: bold;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.chat-actions {
  display: flex;
  gap: 8px;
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

.chat-body {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 12px;
}

.conversation-panel {
  width: 220px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border-right: 1px solid #ebeef5;
  padding-right: 8px;
}

.conversation-title {
  padding: 4px 8px 8px;
  font-size: 13px;
  color: #909399;
}

.conversation-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.empty-tip {
  padding: 12px 8px;
  font-size: 13px;
  color: #c0c4cc;
}

.conversation-item {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px;
  margin-bottom: 4px;
  border-radius: 6px;
  cursor: pointer;
}

.conversation-item:hover {
  background-color: #f5f7fa;
}

.conversation-item-active {
  background-color: #ecf5ff;
}

.conversation-item-main {
  flex: 1;
  min-width: 0;
}

.conversation-item-title {
  font-size: 13px;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conversation-item-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #c0c4cc;
}

.conversation-delete {
  flex-shrink: 0;
}

.chat-main {
  flex: 1;
  min-width: 0;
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

.message-error {
  margin-bottom: 6px;
  font-size: 12px;
  color: #f56c6c;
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
  align-items: stretch;
}

/* 输入框和发送按钮统一高度，避免一高一低 */
.input-bar :deep(.el-textarea__inner) {
  height: 56px;
  box-sizing: border-box;
}

.send-button {
  height: 56px;
  padding: 0 20px;
}
</style>
