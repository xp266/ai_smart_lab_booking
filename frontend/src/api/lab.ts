import { http } from './request'
import type { CreateLabPayload, LabInfo, LabPageQuery, PageResult, UpdateLabPayload } from './types'

/** 分页模糊查询实验室，登录即可调用 */
export const getLabPageListApi = (query: LabPageQuery): Promise<PageResult<LabInfo>> =>
  http.get<PageResult<LabInfo>>('/lab/list', { ...query })

/** 根据 ID 查询实验室详情，登录即可调用 */
export const getLabApi = (labId: number): Promise<LabInfo> => http.get<LabInfo>(`/lab/${labId}`)

/** 管理员新增实验室 */
export const createLabApi = (payload: CreateLabPayload): Promise<LabInfo> =>
  http.post<LabInfo>('/lab', payload)

/** 管理员修改实验室 */
export const updateLabApi = (labId: number, payload: UpdateLabPayload): Promise<LabInfo> =>
  http.put<LabInfo>(`/lab/${labId}`, payload)

/** 管理员删除实验室 */
export const deleteLabApi = (labId: number): Promise<null> => http.delete<null>(`/lab/${labId}`)
