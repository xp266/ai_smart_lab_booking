<template>
  <div>
    <el-card>
      <template #header>
        <span class="page-title">实验室管理</span>
      </template>

      <div class="search-bar">
        <el-input
          v-model="params.key_words"
          placeholder="请输入名称或位置查询"
          class="search-input"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
        <el-button type="success" :icon="Plus" @click="handleCreate">新增</el-button>
      </div>

      <el-table v-loading="loading" :data="tableData" style="width: 100%">
        <el-table-column prop="name" label="名称" min-width="150" />
        <el-table-column label="封面" width="90">
          <template #default="{ row }">
            <el-avatar shape="square" :size="50" :src="row.img ?? undefined" class="lab-cover">
              {{ row.name?.slice(0, 1) ?? '' }}
            </el-avatar>
          </template>
        </el-table-column>
        <el-table-column label="位置" min-width="140">
          <template #default="{ row }">{{ row.location ?? '-' }}</template>
        </el-table-column>
        <el-table-column prop="capacity" label="容纳人数" width="100" />
        <el-table-column label="开放时间" width="140">
          <template #default="{ row }">
            {{ row.open_time && row.close_time ? `${row.open_time} - ${row.close_time}` : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '开放' : '关闭' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" text bg @click="handleEdit(row)">编辑</el-button>
            <el-button type="danger" text bg @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="params.page"
          v-model:page-size="params.page_size"
          :total="total"
          :page-sizes="[10, 20, 50]"
          background
          layout="total, sizes, prev, pager, next"
          @current-change="load"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑实验室' : '新增实验室'"
      width="520px"
      @opened="handleDialogOpened"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px" class="lab-form">
        <el-form-item label="封面">
          <el-upload
            class="cover-uploader"
            :http-request="handleFileUpload"
            :before-upload="beforeCoverUpload"
            :show-file-list="false"
            :disabled="uploading"
            accept="image/jpeg,image/png,image/gif,image/webp"
          >
            <img v-if="form.img" :src="form.img" class="cover" alt="封面" />
            <el-icon v-else class="cover-uploader-icon"><Plus /></el-icon>
          </el-upload>
          <el-button v-if="form.img" link type="danger" @click="form.img = ''">移除封面</el-button>
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入实验室名称" />
        </el-form-item>
        <el-form-item label="位置" prop="location">
          <el-input v-model="form.location" placeholder="请输入位置" />
        </el-form-item>
        <el-form-item label="容纳人数" prop="capacity">
          <el-input-number v-model="form.capacity" :min="1" :max="500" />
        </el-form-item>
        <el-form-item label="开放时间">
          <el-time-picker
            v-model="form.open_time"
            format="HH:mm"
            value-format="HH:mm"
            placeholder="开始"
            class="time-picker"
          />
          <el-time-picker
            v-model="form.close_time"
            format="HH:mm"
            value-format="HH:mm"
            placeholder="结束"
            class="time-picker"
          />
        </el-form-item>
        <el-form-item label="简介" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="请输入简介"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio :value="1">开放</el-radio>
            <el-radio :value="0">关闭</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="formLoading" @click="handleSave">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'LabView' })
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import {
  ElMessage,
  ElMessageBox,
  type FormInstance,
  type FormRules,
  type UploadRawFile,
  type UploadRequestOptions,
} from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'

import { uploadFileApi } from '@/api/file'
import { createLabApi, deleteLabApi, getLabPageListApi, updateLabApi } from '@/api/lab'
import { showApiError } from '@/api/request'
import type { LabInfo } from '@/api/types'

/** 弹窗表单，id 有值表示编辑，为空表示新增 */
interface LabForm {
  id: number | null
  name: string
  location: string
  capacity: number
  open_time: string | null
  close_time: string | null
  description: string
  img: string
  status: 0 | 1
}

const loading = ref(false)
const tableData = ref<LabInfo[]>([])
const total = ref(0)

const dialogVisible = ref(false)
const formLoading = ref(false)
const uploading = ref(false)
const formRef = ref<FormInstance>()

/** 查询条件，page_size 与后端参数名保持一致 */
const params = reactive({
  page: 1,
  page_size: 10,
  key_words: '',
})

/** 新增和编辑共用一个表单，每次打开前重置，避免残留上一次的数据 */
const defaultForm = (): LabForm => ({
  id: null,
  name: '',
  location: '',
  capacity: 20,
  open_time: '08:00',
  close_time: '18:00',
  description: '',
  img: '',
  status: 1,
})

const form = reactive<LabForm>(defaultForm())

const isEdit = computed(() => form.id !== null)

const rules: FormRules<LabForm> = {
  name: [
    { required: true, message: '请输入实验室名称', trigger: 'blur' },
    { max: 50, message: '名称最多 50 个字符', trigger: 'blur' },
  ],
  location: [{ max: 100, message: '位置最多 100 个字符', trigger: 'blur' }],
  capacity: [{ required: true, message: '请输入容纳人数', trigger: 'blur' }],
}

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
const MAX_COVER_MB = 2

/** 上传前校验类型与体积，返回 false 会中断上传 */
const beforeCoverUpload = (rawFile: UploadRawFile): boolean => {
  if (!IMAGE_TYPES.includes(rawFile.type)) {
    ElMessage.error('只能上传 JPG / PNG / GIF / WEBP 图片')
    return false
  }
  if (rawFile.size / 1024 / 1024 > MAX_COVER_MB) {
    ElMessage.error(`图片大小不能超过 ${MAX_COVER_MB}MB`)
    return false
  }
  return true
}

/** 自定义上传：复用项目统一的 axios 实例，自动携带 token 并复用错误提示 */
const handleFileUpload = async (options: UploadRequestOptions): Promise<void> => {
  uploading.value = true
  try {
    const result = await uploadFileApi(options.file)
    form.img = result.url
  } catch (error) {
    showApiError(error)
    throw error
  } finally {
    uploading.value = false
  }
}

/** 加载当前页数据 */
const load = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getLabPageListApi({
      page: params.page,
      page_size: params.page_size,
      // 空字符串会被后端当作「有值」去 like '%%'，这里直接不传
      key_words: params.key_words.trim() || undefined,
    })
    tableData.value = result.list
    total.value = result.total
  } catch (error) {
    showApiError(error)
    // 请求失败时清空列表，避免旧数据误导
    tableData.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

/** 搜索时回到第一页，否则可能停留在超出结果的页码 */
const handleSearch = (): void => {
  params.page = 1
  void load()
}

/** 切换每页条数后也要回到第一页 */
const handleSizeChange = (): void => {
  params.page = 1
  void load()
}

/** 重置表单并打开弹窗 */
const openDialog = (): void => {
  Object.assign(form, defaultForm())
  dialogVisible.value = true
}

const handleCreate = (): void => {
  openDialog()
}

const handleEdit = (row: LabInfo): void => {
  Object.assign(form, {
    id: row.id,
    name: row.name,
    location: row.location ?? '',
    capacity: row.capacity,
    open_time: row.open_time,
    close_time: row.close_time,
    description: row.description ?? '',
    img: row.img ?? '',
    status: row.status === 1 ? 1 : 0,
  })
  dialogVisible.value = true
}

/** 弹窗完全打开后清掉上一次留下的校验提示 */
const handleDialogOpened = (): void => {
  void nextTick(() => formRef.value?.clearValidate())
}

const handleDelete = async (row: LabInfo): Promise<void> => {
  try {
    await ElMessageBox.confirm(`确认删除实验室 [${row.name}] ？`, '确认删除', {
      type: 'warning',
      confirmButtonText: '确定',
      cancelButtonText: '取消',
    })
  } catch {
    // 用户点了取消
    return
  }

  try {
    await deleteLabApi(row.id)
    ElMessage.success('删除成功')
    // 当前页只有一条时删完会变成空页，自动回退一页
    if (tableData.value.length === 1 && params.page > 1) {
      params.page -= 1
    }
    await load()
  } catch (error) {
    showApiError(error)
  }
}

const handleSave = async (): Promise<void> => {
  if (!formRef.value || formLoading.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  if (form.open_time && form.close_time && form.close_time <= form.open_time) {
    ElMessage.error('关闭时间必须晚于开放时间')
    return
  }

  formLoading.value = true
  try {
    // 空串转成 null，后端会把可选字段清空，避免把 '' 写进数据库
    const payload = {
      name: form.name.trim(),
      location: form.location.trim() || null,
      capacity: form.capacity ?? 0,
      open_time: form.open_time || null,
      close_time: form.close_time || null,
      description: form.description.trim() || null,
      img: form.img || null,
      status: form.status,
    }
    if (form.id !== null) {
      await updateLabApi(form.id, payload)
    } else {
      await createLabApi(payload)
    }
    dialogVisible.value = false
    ElMessage.success(isEdit.value ? '修改成功' : '新增成功')
    await load()
  } catch (error) {
    showApiError(error)
  } finally {
    formLoading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.page-title {
  font-size: 16px;
  font-weight: bold;
}

.search-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.search-input {
  width: 240px;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.lab-form {
  padding: 0 30px 0 10px;
}

.lab-cover {
  border-radius: 6px;
}

.cover-uploader :deep(.el-upload) {
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  transition: var(--el-transition-duration-fast);
}

.cover-uploader :deep(.el-upload:hover) {
  border-color: var(--el-color-primary);
}

.cover {
  width: 80px;
  height: 80px;
  display: block;
  object-fit: cover;
}

.cover-uploader-icon {
  font-size: 24px;
  color: #8c939d;
  width: 80px;
  height: 80px;
  text-align: center;
  align-items: center;
}

.time-picker {
  width: 140px;
  margin-right: 8px;
}
</style>
