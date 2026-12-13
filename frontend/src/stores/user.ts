import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { loginApi, registerApi } from '@/api/auth'
import { clearToken, getToken, setToken } from '@/api/request'
import { getUserInfoApi } from '@/api/user'
import type { LoginPayload, RegisterPayload, UserInfo } from '@/api/types'

/** 用户信息在 localStorage 中的键名，用于刷新后恢复登录态 */
const USER_KEY = 'lab_booking_user'

const readCachedUser = (): UserInfo | null => {
  const raw = localStorage.getItem(USER_KEY)
  if (!raw) return null
  try {
    return JSON.parse(raw) as UserInfo
  } catch {
    // 缓存损坏时忽略，避免阻塞启动
    localStorage.removeItem(USER_KEY)
    return null
  }
}

export const useUserStore = defineStore('user', () => {
  const token = ref<string | null>(getToken())
  const user = ref<UserInfo | null>(readCachedUser())

  /** 是否已登录：有 token 即视为已登录，用户信息可后续拉取 */
  const isLoggedIn = computed(() => Boolean(token.value))

  /** 顶栏展示的姓名，未加载完成时回退到账号 */
  const displayName = computed(() => user.value?.name || user.value?.username || '')

  const persistUser = (value: UserInfo | null): void => {
    user.value = value
    if (value) {
      localStorage.setItem(USER_KEY, JSON.stringify(value))
    } else {
      localStorage.removeItem(USER_KEY)
    }
  }

  /** 登录成功后保存凭证 */
  const login = async (payload: LoginPayload): Promise<void> => {
    const result = await loginApi(payload)
    token.value = result.token
    setToken(result.token)
    persistUser(result.user)
  }

  /** 注册成功后直接进入登录态 */
  const register = async (payload: RegisterPayload): Promise<void> => {
    const result = await registerApi(payload)
    token.value = result.token
    setToken(result.token)
    persistUser(result.user)
  }

  /** 拉取最新用户信息，失败时由调用方决定处理方式 */
  const fetchUserInfo = async (): Promise<UserInfo> => {
    const info = await getUserInfoApi()
    persistUser(info)
    return info
  }

  /** 用接口返回的最新用户覆盖本地缓存，供个人信息页保存后同步 */
  const updateUser = (value: UserInfo): void => {
    persistUser(value)
  }

  /** 退出登录，清空本地状态 */
  const logout = (): void => {
    token.value = null
    clearToken()
    persistUser(null)
  }

  return {
    token,
    user,
    isLoggedIn,
    displayName,
    login,
    register,
    fetchUserInfo,
    updateUser,
    logout,
  }
})
