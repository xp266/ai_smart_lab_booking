import { http } from './request'
import type {
  CreateEquipmentPayload,
  EquipmentInfo,
  EquipmentPageQuery,
  PageResult,
  UpdateEquipmentPayload,
} from './types'

/** 分页模糊查询设备，可按实验室筛选，仅管理员可调用 */
export const getEquipmentPageListApi = (
  query: EquipmentPageQuery,
): Promise<PageResult<EquipmentInfo>> =>
  http.get<PageResult<EquipmentInfo>>('/equipment/list', { ...query })

/** 管理员新增设备 */
export const createEquipmentApi = (payload: CreateEquipmentPayload): Promise<EquipmentInfo> =>
  http.post<EquipmentInfo>('/equipment', payload)

/** 管理员修改设备 */
export const updateEquipmentApi = (
  equipmentId: number,
  payload: UpdateEquipmentPayload,
): Promise<EquipmentInfo> => http.put<EquipmentInfo>(`/equipment/${equipmentId}`, payload)

/** 管理员删除设备 */
export const deleteEquipmentApi = (equipmentId: number): Promise<null> =>
  http.delete<null>(`/equipment/${equipmentId}`)
