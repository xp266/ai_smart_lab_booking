import { http } from './request'
import type {
  PageResult,
  UpdatePasswordPayload,
  UpdateUserPayload,
  UserInfo,
  UserPageQuery,
} from './types'

/** 获取当前登录用户信息 */
export const getUserInfoApi = (): Promise<UserInfo> => http.get<UserInfo>('/user/me')

/** 修改当前登录用户信息，返回更新后的用户 */
export const updateUserInfoApi = (payload: UpdateUserPayload): Promise<UserInfo> =>
  http.put<UserInfo>('/user/me', payload)

/** 修改当前登录用户密码，成功接口不返回业务数据 */
export const updatePasswordApi = (payload: UpdatePasswordPayload): Promise<null> =>
  http.put<null>('/user/password', payload)

/** 分页模糊查询用户列表，仅管理员可调用 */
export const getUserPageListApi = (query: UserPageQuery): Promise<PageResult<UserInfo>> =>
  http.get<PageResult<UserInfo>>('/user/list', { ...query })
