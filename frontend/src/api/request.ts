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
  (error: AxiosError<ApiResponse>) => {
    const status = error.response?.status
    const body = error.response?.data

    // 401 表示登录态失效，清理并跳转登录页
    if (status === 401) {
      triggerUnauthorized()
      return Promise.reject(new ApiError(body?.message || '登录已失效，请重新登录', 401))
    }

    if (body && typeof body.code === 'number') {
      const fieldErrors = Array.isArray(body.data) ? (body.data as FieldError[]) : []
      return Promise.reject(new ApiError(body.message || '请求失败', body.code, fieldErrors))
    }

    const fallback =
      error.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : '网络异常，请检查服务是否启动'
    return Promise.reject(new ApiError(fallback, status ?? 0))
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
