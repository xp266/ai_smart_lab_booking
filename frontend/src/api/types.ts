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
  remark: string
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
  audit_reason: string | null
  audited_at: string | null
  create_time: string | null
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

/** 对应后端 ConversationResponse */
export interface ConversationInfo {
  id: number
  title: string
  message_count: number
  last_message_time: string | null
  create_time: string | null
}

/** 工具调用明细，对应后端 ai_usage_logs.tool_calls 与 ai_messages.tool_calls */
export interface ToolCallDetail {
  name: string
  label: string
  arguments?: string
  preview?: string
  duration_ms?: number | null
  sources?: string[]
}

/** 对应后端 ReservationFormResponse，AI 生成的预约确认卡片 */
export interface ReservationFormInfo {
  id: number
  conversation_id: number
  message_id: number
  lab_id: number
  lab_name: string
  equipment_id: number | null
  equipment_name: string | null
  date: string
  start_time: string
  end_time: string
  remark: string | null
  status: number
  reservation_id: number | null
}

/** 对应后端 ReservationFormSubmitRequest */
export interface ReservationFormSubmitPayload {
  lab_id: number
  equipment_id?: number | null
  date: string
  start_time: string
  end_time: string
  remark: string
}

/** 助手消息过程时间线块：一段思考或一次工具调用，按真实发生顺序排列 */
export type ProcessTimelineBlock =
  | { type: 'thinking'; content: string }
  | {
      type: 'tool'
      name: string
      label: string
      arguments?: string
      preview?: string
      duration_ms?: number | null
      sources?: string[]
    }

/** 对应后端 MessageResponse */
export interface ConversationMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  thinking?: string | null
  timeline?: ProcessTimelineBlock[] | null
  status: number
  error_message: string | null
  tool_calls: ToolCallDetail[] | null
  reservation_form: ReservationFormInfo | null
  create_time: string | null
}

/** 对应后端 ReservationFormSubmitResponse */
export interface ReservationFormSubmitResponse {
  form: ReservationFormInfo
  messages: ConversationMessage[]
}

/** 编辑预约卡片时传给前端的表单数据，用于拼装发给 AI 的修改说明 */
export interface ReservationFormEditPayload {
  lab_id: number
  lab_name: string
  equipment_id: number | null
  equipment_name: string | null
  date: string
  start_time: string
  end_time: string
  remark: string
}

/** AI 流式对话的 SSE 事件；thinking / tool_start / tool_end 的 block 为时间线块下标 */
export type ChatStreamEvent =
  | { type: 'meta'; conversation_id: number; request_id: string; title: string }
  | { type: 'status'; message: string }
  | { type: 'thinking'; block?: number; content: string }
  | {
      type: 'tool_start'
      block?: number
      name: string
      label: string
      arguments?: string
    }
  | {
      type: 'tool_end'
      block?: number
      name: string
      label: string
      preview?: string
      duration_ms?: number | null
      sources?: string[]
    }
  | { type: 'token'; content: string }
  | { type: 'reservation_form'; form: ReservationFormInfo }
  | { type: 'done'; message_id?: number }
  | { type: 'error'; message: string; message_id?: number }

/** 对应后端 LlmCallResponse */
export interface LlmCallInfo {
  id: number
  step_no: number
  model: string
  input_tokens: number
  output_tokens: number
  reasoning_tokens: number
  cached_tokens: number
  total_tokens: number
  latency_ms: number
  finish_reason: string | null
}

/** 对应后端 UsageLogResponse */
export interface AiUsageLogInfo {
  id: number
  request_id: string
  user_id: number
  username: string
  user_name: string
  conversation_id: number | null
  conversation_title: string | null
  question: string
  model: string
  status: number
  error_message: string | null
  llm_call_count: number
  tool_call_count: number
  input_tokens: number
  output_tokens: number
  reasoning_tokens: number
  cached_tokens: number
  total_tokens: number
  kb_search_count: number
  first_token_ms: number | null
  duration_ms: number | null
  estimated_cost: number | null
  cache_hit: boolean
  create_time: string | null
}

/** 对应后端 UsageLogDetailResponse */
export interface AiUsageLogDetail extends AiUsageLogInfo {
  answer: string | null
  tool_calls: ToolCallDetail[] | null
  llm_calls: LlmCallInfo[]
}

/** 对应后端 UsageStatsResponse */
export interface UsageStats {
  total_requests: number
  success_count: number
  failed_count: number
  interrupted_count: number
  running_count: number
  total_tokens: number
  input_tokens: number
  output_tokens: number
  reasoning_tokens: number
  cached_tokens: number
  model_cache_hit_rate: number
  kb_search_count: number
  estimated_cost: number | null
}

/** 用量流水查询参数，对应后端 /api/ai/usage/list 的 query */
export interface UsagePageQuery {
  page: number
  page_size: number
  start_date?: string
  end_date?: string
  user_key_words?: string
  status?: number
  cache_hit?: boolean
  model?: string
}
