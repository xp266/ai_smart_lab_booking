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
                class="message-block"
                :class="{
                  'message-block-wide': item.reservationForm || hasProcessPanel(item),
                }"
              >
                <template v-if="item.role === 'assistant'">
                  <div v-if="hasProcessPanel(item)" class="process-panel">
                    <!-- 外层一行摘要：未展开时所有思考/工具合并成这一行 -->
                    <button
                      type="button"
                      class="process-header process-overview"
                      @click="item.processOpen = !item.processOpen"
                    >
                      <el-icon v-if="isProcessActive(item)" class="is-loading process-spinner">
                        <Loading />
                      </el-icon>
                      <el-icon v-else class="process-icon"><Operation /></el-icon>
                      <span class="process-summary">{{ processSummary(item) }}</span>
                      <el-icon
                        class="process-arrow"
                        :class="{ 'process-arrow-open': item.processOpen }"
                      >
                        <ArrowDown />
                      </el-icon>
                    </button>

                    <!-- 展开后按真实发生顺序列出每一步，单步还能继续展开详情 -->
                    <div v-show="item.processOpen" class="process-list">
                      <div
                        v-for="(block, blockIndex) in item.timeline || []"
                        :key="blockIndex"
                        class="process-block"
                      >
                        <template v-if="block.type === 'thinking'">
                          <button
                            type="button"
                            class="process-header process-sub-header"
                            @click="toggleBlock(block)"
                          >
                            <el-icon
                              v-if="isBlockThinkingActive(item, blockIndex)"
                              class="is-loading process-spinner"
                            >
                              <Loading />
                            </el-icon>
                            <el-icon v-else class="process-icon"><Opportunity /></el-icon>
                            <span class="process-summary">
                              {{ isBlockThinkingActive(item, blockIndex) ? '正在思考…' : '思考' }}
                            </span>
                            <el-icon
                              class="process-arrow"
                              :class="{ 'process-arrow-open': block.open }"
                            >
                              <ArrowDown />
                            </el-icon>
                          </button>
                          <div v-show="block.open" class="process-collapse-body">
                            <div class="process-thinking">{{ block.content }}</div>
                          </div>
                        </template>
                        <template v-else>
                          <button
                            type="button"
                            class="process-header process-sub-header"
                            @click="toggleBlock(block)"
                          >
                            <el-icon
                              v-if="block.status === 'running'"
                              class="is-loading process-spinner"
                            >
                              <Loading />
                            </el-icon>
                            <el-icon v-else class="process-icon"><Operation /></el-icon>
                            <span class="process-summary">
                              {{ block.status === 'running' ? `正在${block.label}…` : block.label }}
                            </span>
                            <span v-if="block.durationMs != null" class="process-tool-time">
                              {{ formatDuration(block.durationMs) }}
                            </span>
                            <el-icon
                              class="process-arrow"
                              :class="{ 'process-arrow-open': block.open }"
                            >
                              <ArrowDown />
                            </el-icon>
                          </button>
                          <div v-show="block.open" class="process-collapse-body">
                            <div v-if="block.arguments" class="process-tool-detail">
                              <span class="process-tool-detail-label">入参：</span
                              >{{ formatJsonText(block.arguments) }}
                            </div>
                            <div v-if="block.preview" class="process-tool-detail">
                              <span class="process-tool-detail-label">结果：</span
                              >{{ formatJsonText(block.preview) }}
                            </div>
                            <div
                              v-if="!block.arguments && !block.preview"
                              class="process-tool-detail"
                            >
                              {{ block.status === 'running' ? '工具执行中…' : '无详细内容' }}
                            </div>
                          </div>
                        </template>
                      </div>
                    </div>
                  </div>
                </template>
                <div
                  class="message-bubble"
                  :class="item.role === 'user' ? 'message-bubble-user' : ''"
                >
                  <template v-if="item.role === 'assistant'">
                    <div v-if="item.failed" class="message-error">
                      <span>{{ item.errorMessage || '本次回复失败' }}</span>
                      <el-button
                        v-if="item.retryText && !loading"
                        class="retry-button"
                        link
                        type="primary"
                        size="small"
                        :icon="Refresh"
                        @click="handleRetry(item)"
                      >
                        重试
                      </el-button>
                    </div>
                  </template>
                  <div class="message-content" v-html="renderMarkdown(item.content)"></div>
                </div>
                <ReservationFormCard
                  v-if="item.reservationForm"
                  :form="item.reservationForm"
                  :submitting="submittingFormId === item.reservationForm.id"
                  :disabled="loading"
                  @confirm="handleConfirmForm(item)"
                  @edit="handleEditForm(item)"
                />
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

    <ReservationFormEditDialog
      v-model:visible="editDialogVisible"
      :form="editingForm"
      @confirm="handleEditConfirm"
    />
  </div>
</template>

<script setup lang="ts">
import { nextTick, onActivated, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown,
  Delete,
  Expand,
  Fold,
  Loading,
  Operation,
  Opportunity,
  Plus,
  Refresh,
} from '@element-plus/icons-vue'

import ReservationFormCard from '@/components/ReservationFormCard.vue'
import ReservationFormEditDialog from '@/components/ReservationFormEditDialog.vue'
import {
  chatStreamApi,
  deleteConversationApi,
  getConversationListApi,
  getConversationMessagesApi,
  submitReservationFormApi,
} from '@/api/ai'
import { showApiError } from '@/api/request'
import type {
  ConversationInfo,
  ConversationMessage,
  ProcessTimelineBlock,
  ReservationFormEditPayload,
  ReservationFormInfo,
  ToolCallDetail,
} from '@/api/types'
import { renderMarkdown } from '@/utils/markdown'

// 与布局里的 keep-alive include 对应，用于切换页面后保留当前会话
defineOptions({ name: 'AIChat' })

/** 页面上的一个过程块：一段思考或一次工具调用，各自独立折叠 */
interface ProcessBlockUi {
  type: 'thinking' | 'tool'
  content?: string
  name?: string
  label?: string
  status?: 'running' | 'done'
  arguments?: string
  preview?: string
  durationMs?: number | null
  sources?: string[]
  open: boolean
}

/** 页面上展示的消息，timeline/statusText 只用于展示过程，不会发给后端 */
interface ChatUiMessage {
  role: 'user' | 'assistant'
  content: string
  /** 按「思考→工具→思考→…」真实发生顺序排列的过程块 */
  timeline?: ProcessBlockUi[]
  statusText?: string
  /** 是否正在流式生成 */
  running?: boolean
  /** 正在输出思考内容的块下标，-1 表示当前没有思考块在输出 */
  activeThinkingBlock?: number
  /** 整个思考/工具过程是否展开，默认收起为一行 */
  processOpen?: boolean
  failed?: boolean
  errorMessage?: string
  /** 后端保存的助手消息 ID，失败重试时用来清理旧失败记录 */
  messageId?: number
  /** 重试时重新发送的原始内容 */
  retryText?: string
  /** 重试时原卡片 ID（编辑卡片触发的那轮对话） */
  retrySourceFormId?: number
  /** AI 生成的预约确认卡片，只有带卡片的助手消息才有 */
  reservationForm?: ReservationFormInfo
}

/** 发送消息时的控制参数，重试复用已有用户消息气泡 */
interface SendMessageOptions {
  appendUser?: boolean
  retry?: boolean
  retryMessageId?: number
}

const WELCOME_CONTENT =
  '你好，我是实验室预约助手。可以问我预约规则、开放时间、安全规范；需要预约时，我会生成预约确认卡片，你可以确认或编辑后再提交。'

const conversations = ref<ConversationInfo[]>([])
const conversationLoading = ref(false)
/** 历史会话栏默认隐藏，点击右上角按钮展开 */
const showHistory = ref(false)
const currentConversationId = ref<number | null>(null)
const messages = ref<ChatUiMessage[]>([])
const input = ref('')
const loading = ref(false)
const listRef = ref<HTMLElement>()
/** 正在提交的预约卡片 ID，防止同一张卡片重复点击 */
const submittingFormId = ref<number | null>(null)
const editDialogVisible = ref(false)
const editingForm = ref<ReservationFormInfo | null>(null)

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

const toTimelineBlockUi = (block: ProcessTimelineBlock): ProcessBlockUi =>
  block.type === 'thinking'
    ? { type: 'thinking', content: block.content, open: false }
    : {
        type: 'tool',
        name: block.name,
        label: block.label || block.name,
        status: 'done',
        arguments: block.arguments || undefined,
        preview: block.preview || undefined,
        durationMs: block.duration_ms ?? null,
        sources: block.sources ?? [],
        open: false,
      }

/** 旧数据没有 timeline 字段时的兼容回放：思考在前、工具列表在后 */
const buildLegacyTimeline = (
  thinking: string | null | undefined,
  toolCalls: ToolCallDetail[] | null | undefined,
): ProcessBlockUi[] => {
  const blocks: ProcessBlockUi[] = []
  if (thinking && thinking.trim()) {
    blocks.push({ type: 'thinking', content: thinking, open: false })
  }
  for (const item of toolCalls ?? []) {
    blocks.push({
      type: 'tool',
      name: item.name,
      label: item.label || item.name,
      status: 'done',
      arguments: item.arguments || undefined,
      preview: item.preview || undefined,
      durationMs: item.duration_ms ?? null,
      sources: item.sources ?? [],
      open: false,
    })
  }
  return blocks
}

/** 把后端消息转成页面展示结构，历史回放和提交后追加共用 */
const toUiMessage = (item: ConversationMessage): ChatUiMessage => ({
  role: item.role,
  content: item.content,
  timeline:
    item.role === 'assistant'
      ? item.timeline && item.timeline.length
        ? item.timeline.map(toTimelineBlockUi)
        : buildLegacyTimeline(item.thinking, item.tool_calls)
      : undefined,
  running: false,
  activeThinkingBlock: -1,
  processOpen: false,
  failed: item.role === 'assistant' && item.status !== 1,
  errorMessage:
    item.status === 2
      ? item.error_message || '本次回复失败'
      : item.status === 3
        ? '本次回复已中断'
        : undefined,
  reservationForm: item.reservation_form ?? undefined,
})

/** 历史消息转换，最后一条失败回复可结合上一条用户消息支持重试 */
const toUiMessages = (rows: ConversationMessage[]): ChatUiMessage[] => {
  const result = rows.map((item) => toUiMessage(item))
  const lastIndex = result.length - 1
  const last = result[lastIndex]
  if (last && last.role === 'assistant' && last.failed) {
    const previousUser = result
      .slice(0, lastIndex)
      .reverse()
      .find((item) => item.role === 'user')
    if (previousUser) {
      last.retryText = previousUser.content
      const lastRow = rows[lastIndex]
      if (lastRow) last.messageId = lastRow.id
    }
  }
  return result
}

/** 是否展示过程区：有时间线块，或正在等待首个思考/工具块时展示 */
const hasProcessPanel = (item: ChatUiMessage): boolean =>
  Boolean(item.timeline && item.timeline.length) || showPlaceholderBlock(item)

/** 仅在本轮刚开始、还没收到思考/工具/回答时显示占位行，不产生空的思考折叠框 */
const showPlaceholderBlock = (item: ChatUiMessage): boolean =>
  Boolean(item.running && !(item.timeline && item.timeline.length) && !item.content)

/** 只有当前正在输出思考文本的那个思考块显示转圈，后续块开始后前一个就停止 */
const isBlockThinkingActive = (item: ChatUiMessage, blockIndex: number): boolean =>
  Boolean(item.running && item.activeThinkingBlock === blockIndex)

/** 过程区整体是否仍在进行中（控制外层一行的转圈图标） */
const isProcessActive = (item: ChatUiMessage): boolean =>
  Boolean(
    item.running &&
    (showPlaceholderBlock(item) ||
      item.activeThinkingBlock !== -1 ||
      item.timeline?.some((block) => block.type === 'tool' && block.status === 'running')),
  )

/** 收起时的一行摘要：按顺序合并所有块，超出宽度单行省略 */
const processSummary = (item: ChatUiMessage): string => {
  const parts = (item.timeline ?? []).map((block) =>
    block.type === 'thinking' ? '思考' : block.label || block.name || '工具',
  )
  if (parts.length) return parts.join(' → ')
  if (item.running) return item.statusText || '正在思考…'
  return '思考'
}

const toggleBlock = (block: ProcessBlockUi): void => {
  block.open = !block.open
}

/** 工具入参/结果若是 JSON 则格式化缩进，配合 pre-wrap 完整换行展示 */
const formatJsonText = (text: string): string => {
  const trimmed = text.trim()
  if (!trimmed.startsWith('{') && !trimmed.startsWith('[')) return text
  try {
    return JSON.stringify(JSON.parse(trimmed), null, 2)
  } catch {
    return text
  }
}

const formatDuration = (durationMs: number): string =>
  durationMs >= 1000 ? `${(durationMs / 1000).toFixed(1)}s` : `${durationMs}ms`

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

let conversationRequest = 0

const loadConversationMessages = async (conversationId: number): Promise<void> => {
  const request = ++conversationRequest
  try {
    const rows = await getConversationMessagesApi(conversationId)
    if (request !== conversationRequest || conversationId !== currentConversationId.value) return
    messages.value = toUiMessages(rows)
    scrollToBottom()
  } catch (error) {
    if (request !== conversationRequest || conversationId !== currentConversationId.value) return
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
  conversationRequest += 1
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

/** 新卡片生成后，把页面上对应的旧卡片标成已失效，与后端状态保持一致 */
const expireLocalForm = (formId: number): void => {
  for (const item of messages.value) {
    if (item.reservationForm?.id === formId && item.reservationForm.status === 0) {
      item.reservationForm = { ...item.reservationForm, status: 2 }
    }
  }
}

/** 发送一条消息并消费 SSE 事件，sourceFormId 用于编辑卡片后重新生成 */
const sendMessage = async (
  text: string,
  sourceFormId?: number,
  options: SendMessageOptions = {},
): Promise<void> => {
  if (!text || loading.value) return

  if (options.appendUser !== false) {
    messages.value.push({ role: 'user', content: text })
  }
  loading.value = true

  // 必须用 reactive：普通对象 push 后再改字段，视图可能不更新
  const assistant = reactive<ChatUiMessage>({
    role: 'assistant',
    content: '',
    timeline: [],
    statusText: '正在思考…',
    running: true,
    activeThinkingBlock: -1,
    processOpen: false,
    retryText: text,
    retrySourceFormId: sourceFormId,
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
        } else if (evt.type === 'thinking') {
          const list = assistant.timeline ?? []
          let index = evt.block ?? list.length - 1
          const target = index >= 0 ? list[index] : undefined
          if (!target || target.type !== 'thinking') {
            list.push({ type: 'thinking', content: '', open: false })
            index = list.length - 1
          }
          const block = list[index]
          if (block && block.type === 'thinking') {
            block.content = (block.content ?? '') + (evt.content || '')
          }
          assistant.timeline = list
          assistant.activeThinkingBlock = index
          assistant.statusText = ''
        } else if (evt.type === 'tool_start') {
          const label = evt.label || evt.name || '工具'
          assistant.statusText = ''
          assistant.activeThinkingBlock = -1
          const list = assistant.timeline ?? []
          list.push({
            type: 'tool',
            name: evt.name,
            label,
            status: 'running',
            arguments: evt.arguments || undefined,
            open: false,
          })
          assistant.timeline = list
        } else if (evt.type === 'tool_end') {
          const label = evt.label || evt.name || '工具'
          assistant.statusText = ''
          assistant.activeThinkingBlock = -1
          const list = [...(assistant.timeline ?? [])]
          // 优先用后端传来的时间线块下标精确匹配，兼容并行同名工具调用
          let matchedIndex = evt.block ?? -1
          const candidate = matchedIndex >= 0 ? list[matchedIndex] : undefined
          if (!candidate || candidate.type !== 'tool') {
            matchedIndex = -1
            for (let i = list.length - 1; i >= 0; i -= 1) {
              const item = list[i]
              if (
                item &&
                item.type === 'tool' &&
                item.name === evt.name &&
                item.status === 'running'
              ) {
                matchedIndex = i
                break
              }
            }
          }
          const matched = matchedIndex >= 0 ? list[matchedIndex] : undefined
          if (matched && matched.type === 'tool') {
            list[matchedIndex] = {
              ...matched,
              status: 'done',
              preview: evt.preview || undefined,
              durationMs: evt.duration_ms ?? null,
              sources: evt.sources ?? matched.sources,
            }
          } else {
            list.push({
              type: 'tool',
              name: evt.name,
              label,
              status: 'done',
              preview: evt.preview || undefined,
              durationMs: evt.duration_ms ?? null,
              sources: evt.sources,
              open: false,
            })
          }
          assistant.timeline = list
        } else if (evt.type === 'token') {
          assistant.content += evt.content || ''
          assistant.activeThinkingBlock = -1
          assistant.statusText = ''
        } else if (evt.type === 'reservation_form') {
          // 只有新卡片成功生成时旧卡片才失效，生成失败时旧卡片仍可提交
          if (sourceFormId !== undefined) expireLocalForm(sourceFormId)
          assistant.reservationForm = evt.form
        } else if (evt.type === 'done') {
          assistant.statusText = ''
          if (evt.message_id) assistant.messageId = evt.message_id
        } else if (evt.type === 'error') {
          assistant.statusText = ''
          assistant.failed = true
          assistant.errorMessage = evt.message || '请求失败'
          if (evt.message_id) assistant.messageId = evt.message_id
          if (!assistant.content) {
            assistant.content = evt.message || '请求失败'
          }
          ElMessage.error(evt.message || '请求失败')
        }
        scrollToBottom()
      },
      {
        conversationId: currentConversationId.value,
        sourceFormId,
        retry: options.retry,
        retryMessageId: options.retryMessageId,
      },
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
    assistant.running = false
    assistant.statusText = ''
    assistant.activeThinkingBlock = -1
    if (assistant.timeline) {
      assistant.timeline = assistant.timeline.map((block) =>
        block.type === 'tool' && block.status === 'running' ? { ...block, status: 'done' } : block,
      )
    }
    scrollToBottom()
    // 刷新会话列表，新会话出现在最前，标题与消息数同步更新
    void loadConversations()
  }
}

/** 失败重试：替换失败的气泡并重发同一轮内容，不重复追加用户消息 */
const handleRetry = async (message: ChatUiMessage): Promise<void> => {
  if (loading.value || !message.retryText) return
  const index = messages.value.indexOf(message)
  if (index === -1) return
  const text = message.retryText
  const sourceFormId = message.retrySourceFormId
  const retryMessageId = message.messageId
  messages.value.splice(index, 1)
  await sendMessage(text, sourceFormId, {
    appendUser: false,
    retry: currentConversationId.value !== null,
    retryMessageId,
  })
}

const handleSend = async (): Promise<void> => {
  const text = input.value.trim()
  if (!text || loading.value) return
  input.value = ''
  await sendMessage(text)
}

const handleEditForm = (message: ChatUiMessage): void => {
  const form = message.reservationForm
  if (!form || loading.value || submittingFormId.value !== null) return
  editingForm.value = form
  editDialogVisible.value = true
}

/** 编辑弹窗确认后，把修改后的完整信息发给 AI 重新校验并生成新卡片 */
const handleEditConfirm = (payload: ReservationFormEditPayload): void => {
  const form = editingForm.value
  if (!form || loading.value) return
  const equipmentText =
    payload.equipment_id !== null
      ? `${payload.equipment_name}（ID：${payload.equipment_id}）`
      : '不预约设备'
  const content = [
    '请按修改后的预约信息重新生成预约确认卡片：',
    `实验室：${payload.lab_name}（ID：${payload.lab_id}）`,
    `设备：${equipmentText}`,
    `预约日期：${payload.date}`,
    `预约时段：${payload.start_time}-${payload.end_time}`,
    `备注：${payload.remark}`,
  ].join('\n')
  void sendMessage(content, form.id)
}

const handleConfirmForm = async (message: ChatUiMessage): Promise<void> => {
  const form = message.reservationForm
  if (!form || loading.value || submittingFormId.value !== null) return

  const remark = (form.remark ?? '').trim()
  if (!remark) {
    ElMessage.warning('请先编辑卡片填写预约备注（预约理由）后再提交')
    return
  }

  const target = `${form.lab_name}${form.equipment_name ? ` · ${form.equipment_name}` : ''}`
  try {
    await ElMessageBox.confirm(
      `确认提交「${target}」${form.date} ${form.start_time}-${form.end_time} 的预约？提交后等待管理员审核。`,
      '确认提交预约',
      {
        type: 'warning',
        confirmButtonText: '确认提交',
        cancelButtonText: '再看看',
      },
    )
  } catch {
    // 用户点了取消
    return
  }

  submittingFormId.value = form.id
  try {
    const result = await submitReservationFormApi(form.id, {
      lab_id: form.lab_id,
      equipment_id: form.equipment_id,
      date: form.date,
      start_time: form.start_time,
      end_time: form.end_time,
      remark,
    })
    // 用后端返回的最新卡片替换原卡片状态，再追加确认消息
    const cardMessage = messages.value.find((item) => item.reservationForm?.id === form.id)
    if (cardMessage) {
      cardMessage.reservationForm = result.form
    }
    for (const item of result.messages) {
      messages.value.push(toUiMessage(item))
    }
    ElMessage.success('预约已提交，等待管理员审核')
    scrollToBottom()
    void loadConversations()
  } catch (error) {
    showApiError(error)
  } finally {
    submittingFormId.value = null
  }
}

onMounted(async () => {
  resetMessages()
  await loadConversations()
})

// 从其他页面切回来时恢复消息后滚动到底部
onActivated(() => {
  scrollToBottom()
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

/* 消息气泡与预约卡片纵向排列，带卡片时允许占用更宽的横向空间 */
.message-block {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  max-width: 70%;
  min-width: 0;
}

.message-row-user .message-block {
  align-items: flex-end;
}

.message-block-wide {
  width: min(680px, 82%);
  max-width: 82%;
}

.message-bubble {
  max-width: 100%;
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

.process-panel {
  width: 100%;
  min-width: 260px;
  max-width: 100%;
  /* 抵消 .message-block 的 8px gap，让过程框与正文之间只留 4px */
  margin-bottom: -4px;
  background-color: #f5f7fa;
  border-radius: 6px;
  font-size: 12px;
  color: #909399;
  overflow: hidden;
}

.process-overview {
  min-height: 30px;
}

.process-list {
  border-top: 1px solid #ebeef5;
}

.process-block + .process-block {
  border-top: 1px solid #ebeef5;
}

.process-sub-header {
  padding-left: 12px;
}

.process-header {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-width: 0;
  min-height: 32px;
  box-sizing: border-box;
  padding: 6px 8px;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.process-header:hover {
  background-color: #ecf0f5;
}

.process-spinner {
  flex-shrink: 0;
  color: #409eff;
  animation: process-spin 1s linear infinite;
}

@keyframes process-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.process-icon {
  flex-shrink: 0;
  color: #909399;
}

.process-summary {
  flex: 1;
  min-width: 0;
  color: #606266;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.process-arrow {
  flex-shrink: 0;
  color: #c0c4cc;
  transition: transform 0.2s ease;
}

.process-arrow-open {
  transform: rotate(180deg);
}

.process-collapse-body {
  padding: 6px 10px 10px 28px;
  border-top: 1px dashed #e4e7ed;
}

.process-thinking {
  max-height: 240px;
  overflow-y: auto;
  color: #606266;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.process-tool-time {
  flex-shrink: 0;
  color: #c0c4cc;
}

.process-tool-detail {
  margin-top: 2px;
  color: #606266;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.process-tool-detail-label {
  color: #909399;
}

.message-error {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
  font-size: 12px;
  color: #f56c6c;
}

.retry-button {
  padding: 0;
  height: auto;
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
