<template>
  <div>
    <el-card class="stats-card">
      <template #header>
        <span class="page-title">AI 用量流水</span>
      </template>

      <el-row :gutter="16">
        <el-col v-for="item in statCards" :key="item.label" :xs="12" :sm="12" :md="6">
          <div class="stat-item">
            <div class="stat-label">{{ item.label }}</div>
            <div class="stat-value">{{ item.value }}</div>
            <div class="stat-desc">{{ item.desc }}</div>
          </div>
        </el-col>
      </el-row>
    </el-card>

    <el-card>
      <div class="filter-bar">
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          :shortcuts="dateShortcuts"
          :disabled-date="disableFutureDate"
          unlink-panels
          class="date-picker"
          @change="handleSearch"
        />
        <el-input
          v-model="params.user_key_words"
          placeholder="用户账号或姓名"
          class="filter-input"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-select
          v-model="params.status"
          placeholder="状态"
          class="filter-select"
          clearable
          @change="handleSearch"
          @clear="handleSearch"
        >
          <el-option :value="0" label="处理中" />
          <el-option :value="1" label="成功" />
          <el-option :value="2" label="失败" />
          <el-option :value="3" label="已中断" />
        </el-select>
        <el-select
          v-model="params.cache_hit"
          placeholder="缓存命中"
          class="filter-select"
          clearable
          @change="handleSearch"
          @clear="handleSearch"
        >
          <el-option :value="true" label="有命中" />
          <el-option :value="false" label="未命中" />
        </el-select>
        <el-select
          v-model="params.model"
          placeholder="模型"
          class="filter-input"
          clearable
          @change="handleSearch"
          @clear="handleSearch"
        >
          <el-option v-for="item in modelOptions" :key="item" :value="item" :label="item" />
        </el-select>
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
        <el-button @click="handleReset">重置</el-button>
      </div>

      <el-table v-loading="loading" :data="tableData" style="width: 100%">
        <!-- 所有内容列都用 min-width，多余宽度按比例分散到各列，避免单列被拉出大片空白 -->
        <el-table-column label="时间" min-width="170">
          <template #default="{ row }">{{ row.create_time ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="用户" min-width="110">
          <template #default="{ row }">
            <div>{{ row.user_name }}</div>
            <div class="sub-text">{{ row.username }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Token" min-width="190">
          <template #default="{ row }">
            <div>总计 {{ row.total_tokens }}</div>
            <div class="sub-text">输入 {{ row.input_tokens }} / 输出 {{ row.output_tokens }}</div>
          </template>
        </el-table-column>
        <el-table-column label="耗时" min-width="120" align="center">
          <template #default="{ row }">
            <div>首字 {{ formatMs(row.first_token_ms) }}</div>
            <div class="sub-text">总 {{ formatMs(row.duration_ms) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="调用" min-width="110" align="center">
          <template #default="{ row }">
            <div>模型 {{ row.llm_call_count }} 次</div>
            <div class="sub-text">工具 {{ row.tool_call_count }} 次</div>
          </template>
        </el-table-column>
        <el-table-column label="预估费用" min-width="100" align="right">
          <template #default="{ row }">
            {{ formatCost(row.estimated_cost) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right" align="center">
          <template #default="{ row }">
            <el-button type="primary" text bg @click="handleDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="params.page"
          v-model:page-size="params.page_size"
          :total="total"
          :page-sizes="[10, 20, 50]"
          background
          layout="total, sizes, prev, pager, next"
          @current-change="load"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <el-drawer v-model="detailVisible" title="流水详情" size="680px">
      <div v-if="detail" v-loading="detailLoading" class="detail-body">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="请求 ID" :span="2">
            {{ detail.request_id }}
          </el-descriptions-item>
          <el-descriptions-item label="用户">
            {{ detail.user_name }}（{{ detail.username }}）
          </el-descriptions-item>
          <el-descriptions-item label="时间">
            {{ detail.create_time ?? '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="模型">{{ detail.model }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusType(detail.status)">{{ statusText(detail.status) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="会话" :span="2">
            {{ detail.conversation_title || '-' }}
          </el-descriptions-item>
          <el-descriptions-item v-if="detail.error_message" label="错误信息" :span="2">
            <span class="error-text">{{ detail.error_message }}</span>
          </el-descriptions-item>
        </el-descriptions>

        <div class="detail-section-title">用量汇总</div>
        <el-descriptions :column="3" border>
          <el-descriptions-item label="输入 Token">{{ detail.input_tokens }}</el-descriptions-item>
          <el-descriptions-item label="输出 Token">{{ detail.output_tokens }}</el-descriptions-item>
          <el-descriptions-item label="总 Token">{{ detail.total_tokens }}</el-descriptions-item>
          <el-descriptions-item label="推理 Token">
            {{ detail.reasoning_tokens }}
          </el-descriptions-item>
          <el-descriptions-item label="模型缓存 Token">
            {{ detail.cached_tokens }}
          </el-descriptions-item>
          <el-descriptions-item label="首字耗时">
            {{ formatMs(detail.first_token_ms) }}
          </el-descriptions-item>
          <el-descriptions-item label="总耗时">
            {{ formatMs(detail.duration_ms) }}
          </el-descriptions-item>
          <el-descriptions-item label="预估费用">
            {{ formatCost(detail.estimated_cost) }}
          </el-descriptions-item>
        </el-descriptions>

        <div class="detail-section-title">用户问题</div>
        <div class="detail-text">{{ detail.question }}</div>

        <div class="detail-section-title">助手回答</div>
        <div class="detail-answer" v-html="renderMarkdown(detail.answer || '（无回答内容）')"></div>

        <div class="detail-section-title">模型调用明细（{{ detail.llm_calls.length }} 次）</div>
        <el-table :data="detail.llm_calls" size="small" style="width: 100%">
          <el-table-column prop="step_no" label="步骤" width="60" />
          <el-table-column prop="model" label="模型" min-width="140" />
          <el-table-column prop="input_tokens" label="输入" width="70" />
          <el-table-column prop="output_tokens" label="输出" width="70" />
          <el-table-column prop="reasoning_tokens" label="推理" width="70" />
          <el-table-column prop="cached_tokens" label="缓存" width="70" />
          <el-table-column prop="total_tokens" label="总计" width="70" />
          <el-table-column label="耗时" width="80">
            <template #default="{ row }">{{ formatMs(row.latency_ms) }}</template>
          </el-table-column>
          <el-table-column label="结束原因" width="100">
            <template #default="{ row }">{{ row.finish_reason ?? '-' }}</template>
          </el-table-column>
        </el-table>

        <div class="detail-section-title">
          工具调用明细（{{ (detail.tool_calls ?? []).length }} 次）
        </div>
        <el-table :data="detail.tool_calls ?? []" size="small" style="width: 100%">
          <el-table-column prop="label" label="工具" width="140" />
          <el-table-column label="参数" min-width="160">
            <template #default="{ row }">{{ row.arguments || '-' }}</template>
          </el-table-column>
          <el-table-column label="结果预览" min-width="200">
            <template #default="{ row }">{{ row.preview || '-' }}</template>
          </el-table-column>
          <el-table-column label="耗时" width="80">
            <template #default="{ row }">{{ formatMs(row.duration_ms) }}</template>
          </el-table-column>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'

import {
  getUsageDetailApi,
  getUsageModelsApi,
  getUsagePageListApi,
  getUsageStatsApi,
} from '@/api/aiUsage'
import { showApiError } from '@/api/request'
import type { AiUsageLogDetail, AiUsageLogInfo, UsageStats } from '@/api/types'
import { renderMarkdown } from '@/utils/markdown'

type TagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

const STATUS_TYPE: Record<number, TagType> = {
  0: 'warning',
  1: 'success',
  2: 'danger',
  3: 'info',
}

const STATUS_TEXT: Record<number, string> = {
  0: '处理中',
  1: '成功',
  2: '失败',
  3: '已中断',
}

const statusType = (status: number): TagType => STATUS_TYPE[status] ?? 'info'
const statusText = (status: number): string => STATUS_TEXT[status] ?? '-'

const formatMs = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return '-'
  return value >= 1000 ? `${(value / 1000).toFixed(2)}s` : `${value}ms`
}

const formatCost = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return '-'
  return `$${value.toFixed(6).replace(/\.?0+$/, '')}`
}

const startOfToday = (): Date => {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return today
}

const shiftDays = (days: number): Date => {
  const date = startOfToday()
  date.setDate(date.getDate() + days)
  return date
}

/** 用量流水只记录已发生的调用，未来日期不可选 */
const disableFutureDate = (date: Date): boolean => date.getTime() > startOfToday().getTime()

const dateShortcuts = [
  { text: '今天', value: () => [startOfToday(), startOfToday()] },
  { text: '近 7 天', value: () => [shiftDays(-6), startOfToday()] },
  { text: '近 30 天', value: () => [shiftDays(-29), startOfToday()] },
  {
    text: '本月',
    value: () => {
      const today = startOfToday()
      return [new Date(today.getFullYear(), today.getMonth(), 1), today]
    },
  },
  {
    text: '上月',
    value: () => {
      const today = startOfToday()
      return [
        new Date(today.getFullYear(), today.getMonth() - 1, 1),
        new Date(today.getFullYear(), today.getMonth(), 0),
      ]
    },
  },
]

const loading = ref(false)
const tableData = ref<AiUsageLogInfo[]>([])
const total = ref(0)
const modelOptions = ref<string[]>([])
const stats = ref<UsageStats | null>(null)
const dateRange = ref<[string, string] | null>(null)

const params = reactive<{
  page: number
  page_size: number
  user_key_words: string
  status: number | null
  cache_hit: boolean | null
  model: string
}>({
  page: 1,
  page_size: 10,
  user_key_words: '',
  status: null,
  cache_hit: null,
  model: '',
})

const statCards = computed(() => {
  const data = stats.value
  return [
    {
      label: '请求总数',
      value: data ? data.total_requests : '-',
      desc: data
        ? `成功 ${data.success_count} / 失败 ${data.failed_count} / 中断 ${data.interrupted_count}`
        : '',
    },
    {
      label: '总 Token',
      value: data ? data.total_tokens.toLocaleString() : '-',
      desc: data
        ? `输入 ${data.input_tokens} / 输出 ${data.output_tokens} / 推理 ${data.reasoning_tokens}`
        : '',
    },
    {
      label: '模型缓存命中',
      value: data ? `${data.model_cache_hit_rate}%` : '-',
      desc: data ? `缓存命中 ${data.cached_tokens} token` : '',
    },
    {
      label: '预估费用',
      value: data ? formatCost(data.estimated_cost) : '-',
      desc: data
        ? data.estimated_cost === null
          ? '未匹配到模型单价'
          : '按 models.dev 单价估算'
        : '',
    },
  ]
})

const loadStats = async (): Promise<void> => {
  try {
    stats.value = await getUsageStatsApi({
      start_date: dateRange.value?.[0] || undefined,
      end_date: dateRange.value?.[1] || undefined,
      user_key_words: params.user_key_words.trim() || undefined,
      status: params.status ?? undefined,
      cache_hit: params.cache_hit ?? undefined,
      model: params.model || undefined,
    })
  } catch (error) {
    showApiError(error)
  }
}

const loadModels = async (): Promise<void> => {
  try {
    modelOptions.value = await getUsageModelsApi()
  } catch {
    modelOptions.value = []
  }
}

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getUsagePageListApi({
      page: params.page,
      page_size: params.page_size,
      start_date: dateRange.value?.[0] || undefined,
      end_date: dateRange.value?.[1] || undefined,
      user_key_words: params.user_key_words.trim() || undefined,
      status: params.status ?? undefined,
      cache_hit: params.cache_hit ?? undefined,
      model: params.model || undefined,
    })
    tableData.value = result.list
    total.value = result.total
  } catch (error) {
    showApiError(error)
    tableData.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

const handleSearch = (): void => {
  params.page = 1
  void load()
  void loadStats()
}

const handleSizeChange = (): void => {
  params.page = 1
  void load()
}

const handleReset = (): void => {
  dateRange.value = null
  params.user_key_words = ''
  params.status = null
  params.cache_hit = null
  params.model = ''
  params.page = 1
  void load()
  void loadStats()
}

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<AiUsageLogDetail | null>(null)

const handleDetail = async (row: AiUsageLogInfo): Promise<void> => {
  detailVisible.value = true
  detail.value = null
  detailLoading.value = true
  try {
    detail.value = await getUsageDetailApi(row.id)
  } catch (error) {
    showApiError(error)
    ElMessage.error('加载详情失败')
  } finally {
    detailLoading.value = false
  }
}

onMounted(() => {
  void load()
  void loadStats()
  void loadModels()
})
</script>

<style scoped>
.page-title {
  font-size: 16px;
  font-weight: bold;
}

.stats-card {
  margin-bottom: 16px;
}

.stat-item {
  padding: 4px 4px 12px;
}

.stat-label {
  font-size: 13px;
  color: #909399;
}

.stat-value {
  margin-top: 8px;
  font-size: 20px;
  font-weight: 700;
  color: #303133;
  word-break: break-all;
}

.stat-desc {
  margin-top: 6px;
  font-size: 12px;
  color: #c0c4cc;
  line-height: 1.5;
}

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.date-picker {
  width: 280px;
}

.date-picker :deep(.el-range-input) {
  font-variant-numeric: tabular-nums;
}

.filter-input {
  width: 170px;
}

.filter-select {
  width: 120px;
}

.sub-text {
  margin-top: 2px;
  font-size: 12px;
  color: #909399;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.detail-body {
  padding: 0 8px 24px;
}

.detail-section-title {
  margin: 16px 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.detail-text {
  padding: 10px 12px;
  background-color: #f5f7fa;
  border-radius: 6px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.detail-answer {
  padding: 10px 12px;
  background-color: #fafafa;
  border-radius: 6px;
  line-height: 1.7;
  word-break: break-word;
}

.detail-answer :deep(p) {
  margin: 0 0 8px;
}

.detail-answer :deep(ul),
.detail-answer :deep(ol) {
  margin: 0 0 8px;
  padding-left: 20px;
}

.detail-answer :deep(pre) {
  margin: 0 0 8px;
  padding: 8px;
  overflow-x: auto;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.error-text {
  color: #f56c6c;
}
</style>
