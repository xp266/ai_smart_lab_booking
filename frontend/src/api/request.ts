import axios, {
  AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type AxiosResponse,
} from 'axios'
import { ElMessage } from 'element-plus'

import type { ApiResponse, FieldError } from './types'

/** token 在 localStorage 中的键名 */
export const TOKEN_KEY = 'lab_booking_token'

export const getToken = (): string | null => localStorage.getItem(TOKEN_KEY)
export const setToken = (token: string): void => localStorage.setItem(TOKEN_KEY, token)
export const clearToken = (): void => localStorage.removeItem(TOKEN_KEY)

/** 401 时通知外部跳转登录页，避免在此处直接依赖 router 造成循环引用 */
type UnauthorizedHandler = () => void
let onUnauthorized: UnauthorizedHandler | null = null

export const setUnauthorizedHandler = (handler: UnauthorizedHandler): void => {
  onUnauthorized = handler
}

/** 手动触发登录失效处理，供不走 axios 的 fetch 请求（如 SSE）使用 */
export const triggerUnauthorized = (): void => {
  clearToken()
  onUnauthorized?.()
}

const service: AxiosInstance = axios.create({
  // 开发环境由 vite 的 proxy 转发到后端，见 vite.config.ts
  baseURL: '/api',
  timeout: 10000,
})

// 请求拦截：自动携带 token
service.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

/** 业务异常，携带后端返回的 code 与字段级错误 */
export class ApiError extends Error {
  code: number
  fieldErrors: FieldError[]

  constructor(message: string, code: number, fieldErrors: FieldError[] = []) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.fieldErrors = fieldErrors
  }
}

// 响应拦截：拆信封，失败统一抛 ApiError
// 后端刚启动或热重载时连接会被拒绝，对幂等的 GET 做短暂重试等待端口恢复
type RetryableConfig = AxiosRequestConfig & { retryCount?: number }

const RETRYABLE_STATUS = new Set([502, 503, 504])
const MAX_RETRY_COUNT = 2
const RETRY_DELAY = 500

/** 判断响应体是否为后端统一信封，代理报错、纯文本堆栈等都不是 */
const isApiResponse = (body: unknown): body is ApiResponse =>
  typeof body === 'object' && body !== null && typeof (body as ApiResponse).code === 'number'

/** 仅连接类错误可重试：拿到统一信封的业务错误重试没有意义 */
const isRetryableError = (error: AxiosError<ApiResponse>): boolean => {
  // 超时和主动取消不重试，避免成倍拉长等待
  if (error.code === 'ECONNABORTED' || error.code === 'ERR_CANCELED') return false
  if (isApiResponse(error.response?.data)) return false
  const status = error.response?.status
  // 未拿到响应（连接被拒、网络中断）或代理/网关的 502、503、504 才重试
  return status === undefined || RETRYABLE_STATUS.has(status)
}

service.interceptors.response.use(
  (response: AxiosResponse<ApiResponse>) => {
    const body = response.data
    // 后端统一信封，code 为 200 视为成功
    if (body && typeof body.code === 'number' && body.code !== 200) {
      const fieldErrors = Array.isArray(body.data) ? (body.data as FieldError[]) : []
      throw new ApiError(body.message || '请求失败', body.code, fieldErrors)
    }
    return body?.data as never
  },
  async (error: AxiosError<ApiResponse>) => {
    const config = error.config as RetryableConfig | undefined
    const retryCount = config?.retryCount ?? 0
    if (
      config &&
      config.method?.toLowerCase() === 'get' &&
      retryCount < MAX_RETRY_COUNT &&
      isRetryableError(error)
    ) {
      const nextRetry = retryCount + 1
      config.retryCount = nextRetry
      await new Promise<void>((resolve) => {
        setTimeout(resolve, RETRY_DELAY * nextRetry)
      })
      return service.request(config)
    }

    const status = error.response?.status
    const body = error.response?.data

    // 401 表示登录态失效，清理并跳转登录页
    if (status === 401) {
      triggerUnauthorized()
      return Promise.reject(new ApiError(body?.message || '登录已失效，请重新登录', 401))
    }

    if (isApiResponse(body)) {
      const fieldErrors = Array.isArray(body.data) ? (body.data as FieldError[]) : []
      return Promise.reject(new ApiError(body.message || '请求失败', body.code, fieldErrors))
    }

    // 有响应但不是统一信封：开发代理 502（后端未就绪）、网关错误页或纯文本堆栈
    if (status !== undefined) {
      const message = RETRYABLE_STATUS.has(status)
        ? '服务暂时不可用，请稍后重试'
        : `服务异常（HTTP ${status}），请稍后重试`
      return Promise.reject(new ApiError(message, status))
    }

    const fallback =
      error.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : '网络异常，请检查服务是否启动'
    return Promise.reject(new ApiError(fallback, 0))
  },
)

/** 类型化请求方法：返回值即信封中的 data */
export const http = {
  get: <T>(url: string, params?: Record<string, unknown>, config?: AxiosRequestConfig) =>
    service.get(url, { ...config, params }) as unknown as Promise<T>,
  post: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    service.post(url, data, config) as unknown as Promise<T>,
  put: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    service.put(url, data, config) as unknown as Promise<T>,
  delete: <T>(url: string, config?: AxiosRequestConfig) =>
    service.delete(url, config) as unknown as Promise<T>,
}

/** 统一提示错误信息，字段级错误优先展示 */
export const showApiError = (error: unknown): void => {
  if (error instanceof ApiError) {
    const first = error.fieldErrors[0]
    ElMessage.error(first ? `${error.message}：${first.message}` : error.message)
    return
  }
  ElMessage.error('操作失败，请稍后重试')
}

export default service
