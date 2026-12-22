import { http } from './request'
import type {
  AiUsageLogDetail,
  AiUsageLogInfo,
  PageResult,
  UsagePageQuery,
  UsageStats,
} from './types'

/** 分页查询 AI 用量流水，仅管理员可调用 */
export const getUsagePageListApi = (query: UsagePageQuery): Promise<PageResult<AiUsageLogInfo>> =>
  http.get<PageResult<AiUsageLogInfo>>('/ai/usage/list', { ...query })

/** 获取 AI 用量统计，仅管理员可调用 */
export const getUsageStatsApi = (query: {
  start_date?: string
  end_date?: string
  user_key_words?: string
  status?: number
  cache_hit?: boolean
  model?: string
}): Promise<UsageStats> => http.get<UsageStats>('/ai/usage/stats', { ...query })

/** 获取流水里出现过的模型名称 */
export const getUsageModelsApi = (): Promise<string[]> => http.get<string[]>('/ai/usage/models')

/** 获取单条用量流水详情 */
export const getUsageDetailApi = (logId: number): Promise<AiUsageLogDetail> =>
  http.get<AiUsageLogDetail>(`/ai/usage/${logId}`)
