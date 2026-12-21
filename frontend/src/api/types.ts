/** 与后端 app/schemas 对应的类型定义 */

/** 统一响应信封，对应后端 app/common/response.py */
export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

/** 参数校验失败时 data 的结构 */
export interface FieldError {
  field: string
  message: string
}

/** 对应后端 UserResponse */
export interface UserInfo {
  id: number
  username: string
  name: string
  role: string
  phone: string | null
  email: string
  avatar: string | null
  signature: string | null
  status: number
}

/** 对应后端 LoginResponse，注册接口返回结构相同 */
export interface AuthResult {
  token: string
  user: UserInfo
}

/** 对应后端 LoginRequest，account 为用户名或邮箱 */
export interface LoginPayload {
  account: string
  password: string
}

/** 对应后端 RegisterRequest，email 为必填 */
export interface RegisterPayload {
  username: string
  password: string
  email: string
  name?: string
  phone?: string
}

/** 对应后端 UserUpdate，全部可选，未提交的字段保持原值 */
export interface UpdateUserPayload {
  name?: string
  email?: string
  phone?: string | null
  avatar?: string | null
}

/** 对应后端 UserCreateRequest，name 不传时后端会回退为 username */
export interface CreateUserPayload {
  username: string
  password: string
  name?: string
  email: string
  phone?: string | null
  avatar?: string | null
  role?: 'student' | 'admin'
  status?: 0 | 1
}

/** 管理员更新用户，对应后端 UserUpdateRequest（比个人资料多 role / status） */
export interface AdminUpdateUserPayload {
  name?: string
  email?: string
  phone?: string | null
  avatar?: string | null
  role?: 'student' | 'admin'
  status?: 0 | 1
}

/** 对应后端 FileResponse，上传成功后返回可直接访问的相对地址 */
export interface UploadedFile {
  original_name: string
  disk_name: string
  size: number
  url: string
}

/** 对应后端 PasswordUpdateRequest */
export interface UpdatePasswordPayload {
  old_password: string
  new_password: string
}

/** 对应后端 PageResponse，list 为当前页数据 */
export interface PageResult<T> {
  list: T[]
  total: number
}

/** 用户列表查询参数，对应后端 /api/user/list 的 query */
export interface UserPageQuery {
  page: number
  page_size: number
  key_words?: string
}

/** 对应后端 LabResponse */
export interface LabInfo {
  id: number
  name: string
  location: string | null
  capacity: number
  open_time: string | null
  close_time: string | null
  description: string | null
  img: string | null
  status: number
}

/** 对应后端 LabCreateRequest */
export interface CreateLabPayload {
  name: string
  location?: string | null
  capacity?: number
  open_time?: string | null
  close_time?: string | null
  description?: string | null
  img?: string | null
  status?: 0 | 1
}

/** 对应后端 LabUpdateRequest，全部可选，未提交的字段保持原值 */
export interface UpdateLabPayload {
  name?: string
  location?: string | null
  capacity?: number
  open_time?: string | null
  close_time?: string | null
  description?: string | null
  img?: string | null
  status?: 0 | 1
}

/** 实验室列表查询参数，对应后端 /api/lab/list 的 query */
export interface LabPageQuery {
  page: number
  page_size: number
  key_words?: string
  status?: 0 | 1
}

/** 对应后端 EquipmentResponse */
export interface EquipmentInfo {
  id: number
  lab_id: number
  lab_name: string | null
  name: string
  description: string | null
  img: string | null
  spec: string | null
  quantity: number
  status: number
}

/** 对应后端 EquipmentCreateRequest */
export interface CreateEquipmentPayload {
  lab_id: number
  name: string
  description?: string | null
  img?: string | null
  spec?: string | null
  quantity?: number
  status?: 0 | 1
}

/** 对应后端 EquipmentUpdateRequest，全部可选，未提交的字段保持原值 */
export interface UpdateEquipmentPayload {
  lab_id?: number
  name?: string
  description?: string | null
  img?: string | null
  spec?: string | null
  quantity?: number
  status?: 0 | 1
}

/** 设备列表查询参数，对应后端 /api/equipment/list 的 query */
export interface EquipmentPageQuery {
  page: number
  page_size: number
  key_words?: string
  lab_id?: number
}

/** 对应后端 ReservationCreateRequest，equipment_id 为空表示只预约实验室 */
export interface CreateReservationPayload {
  lab_id: number
  equipment_id?: number | null
  date: string
  start_time: string
  end_time: string
  remark?: string | null
}

/** 对应后端 ReservationResponse，type 由后端按 equipment_id 计算：设备 / 实验室 */
export interface ReservationInfo {
  id: number
  user_id: number
  user_name: string | null
  lab_id: number
  lab_name: string | null
  equipment_id: number | null
  equipment_name: string | null
  type: string | null
  date: string
  start_time: string
  end_time: string
  remark: string | null
  status: number
}

/** 预约列表查询参数，对应后端 /api/reservation/list 的 query */
export interface ReservationPageQuery {
  page: number
  page_size: number
  status?: number
}

/** 对话消息，role 只允许 user 或 assistant */
export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

/** AI 流式对话的 SSE 事件 */
export type ChatStreamEvent =
  | { type: 'status'; message: string }
  | { type: 'tool_start'; name: string; label: string }
  | { type: 'tool_end'; name: string; label: string; preview?: string }
  | { type: 'token'; content: string }
  | { type: 'done' }
  | { type: 'error'; message: string }
