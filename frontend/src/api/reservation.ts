import { http } from './request'
import type {
  CreateReservationPayload,
  PageResult,
  ReservationInfo,
  ReservationPageQuery,
} from './types'

/** 提交预约，登录用户可调用 */
export const createReservationApi = (payload: CreateReservationPayload): Promise<null> =>
  http.post<null>('/reservation', payload)

/** 分页查询预约记录，学生只看自己，管理员看全部 */
export const getReservationPageListApi = (
  query: ReservationPageQuery,
): Promise<PageResult<ReservationInfo>> =>
  http.get<PageResult<ReservationInfo>>('/reservation/list', { ...query })

/** 取消预约，仅本人待审核的预约可以取消 */
export const cancelReservationApi = (reservationId: number): Promise<null> =>
  http.put<null>(`/reservation/${reservationId}/cancel`)

/** 管理员审核预约，1-通过，2-拒绝 */
export const auditReservationApi = (reservationId: number, status: 1 | 2): Promise<null> =>
  http.put<null>(`/reservation/${reservationId}/audit`, { status })
