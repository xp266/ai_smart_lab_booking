import { http } from './request'
import type { AuthResult, LoginPayload, RegisterPayload, UserInfo } from './types'

/** 登录，成功后返回 token 与用户信息 */
export const loginApi = (payload: LoginPayload): Promise<AuthResult> =>
  http.post<AuthResult>('/auth/login', payload)

/** 注册，成功后直接返回 token 与用户信息 */
export const registerApi = (payload: RegisterPayload): Promise<AuthResult> =>
  http.post<AuthResult>('/auth/register', payload)

/** 获取当前登录用户信息 */
export const getUserInfoApi = (): Promise<UserInfo> => http.get<UserInfo>('/user/info')
