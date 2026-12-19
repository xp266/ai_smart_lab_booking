import { http } from './request'
import type { CreateReservationPayload } from './types'

/** 提交预约，登录用户可调用 */
export const createReservationApi = (payload: CreateReservationPayload): Promise<null> =>
  http.post<null>('/reservation', payload)
