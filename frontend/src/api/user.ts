import { http } from './request'
import type { UpdateUserPayload, UserInfo } from './types'

/** 获取当前登录用户信息 */
export const getUserInfoApi = (): Promise<UserInfo> => http.get<UserInfo>('/user/info')

/** 修改当前登录用户信息，返回更新后的用户 */
export const updateUserInfoApi = (payload: UpdateUserPayload): Promise<UserInfo> =>
  http.put<UserInfo>('/user/update', payload)
