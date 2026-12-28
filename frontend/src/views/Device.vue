<template>
  <div>
    <el-card>
      <template #header>
        <span class="page-title">实验室设备管理</span>
      </template>

      <div class="search-bar">
        <el-input
          v-model="params.key_words"
          placeholder="请输入设备名称查询"
          class="search-input"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-select
          v-model="params.lab_id"
          placeholder="请选择实验室"
          class="lab-select"
          clearable
          @change="handleSearch"
          @clear="handleSearch"
        >
          <el-option
            v-for="item in labOptions"
            :key="item.id"
            :label="item.name"
            :value="item.id"
          />
        </el-select>
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
        <el-button type="success" :icon="Plus" @click="handleCreate">新增</el-button>
      </div>

      <el-table v-loading="loading" :data="tableData" style="width: 100%">
        <el-table-column label="所属实验室" min-width="140">
          <template #default="{ row }">{{ row.lab_name ?? '-' }}</template>
        </el-table-column>
        <el-table-column prop="name" label="设备名称" min-width="140" />
        <el-table-column label="图片" width="90">
          <template #default="{ row }">
            <el-avatar shape="square" :size="50" :src="row.img ?? undefined" class="equipment-img">
              {{ row.name?.slice(0, 1) ?? '' }}
            </el-avatar>
          </template>
        </el-table-column>
        <el-table-column label="型号规格" min-width="140">
          <template #default="{ row }">{{ row.spec ?? '-' }}</template>
        </el-table-column>
        <el-table-column prop="quantity" label="数量" width="80" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '正常' : '维修' }}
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
      :title="isEdit ? '编辑设备' : '新增设备'"
      width="480px"
      @opened="handleDialogOpened"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
        class="equipment-form"
      >
        <el-form-item label="所属实验室" prop="lab_id">
          <el-select v-model="form.lab_id" placeholder="请选择实验室" class="full-width">
            <el-option
              v-for="item in labOptions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="设备名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入设备名称" />
        </el-form-item>
        <el-form-item label="说明" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="请输入说明"
          />
        </el-form-item>
        <el-form-item label="图片">
          <el-upload
            class="image-uploader"
            :http-request="handleFileUpload"
            :before-upload="beforeImageUpload"
            :show-file-list="false"
            :disabled="uploading"
            accept="image/jpeg,image/png,image/gif,image/webp"
          >
            <img v-if="form.img" :src="form.img" class="equipment-image" alt="图片" />
            <el-icon v-else class="image-uploader-icon"><Plus /></el-icon>
          </el-upload>
          <el-button v-if="form.img" link type="danger" @click="form.img = ''">移除图片</el-button>
        </el-form-item>
        <el-form-item label="型号规格" prop="spec">
          <el-input v-model="form.spec" placeholder="例如 RTX4090 24G" />
        </el-form-item>
        <el-form-item label="数量" prop="quantity">
          <el-input-number v-model="form.quantity" :min="1" :max="999" />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio :value="1">正常</el-radio>
            <el-radio :value="0">维修</el-radio>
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
defineOptions({ name: 'DeviceView' })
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

import {
  createEquipmentApi,
  deleteEquipmentApi,
  getEquipmentPageListApi,
  updateEquipmentApi,
} from '@/api/equipment'
import { uploadFileApi } from '@/api/file'
import { getLabPageListApi } from '@/api/lab'
import { showApiError } from '@/api/request'
import type { EquipmentInfo, LabInfo } from '@/api/types'

/** 弹窗表单，id 有值表示编辑，为空表示新增 */
interface EquipmentForm {
  id: number | null
  lab_id: number | null
  name: string
  description: string
  img: string
  spec: string
  quantity: number
  status: 0 | 1
}

const loading = ref(false)
const tableData = ref<EquipmentInfo[]>([])
const labOptions = ref<LabInfo[]>([])
const total = ref(0)

const dialogVisible = ref(false)
const formLoading = ref(false)
const uploading = ref(false)
const formRef = ref<FormInstance>()

/** 查询条件，page_size 与后端参数名保持一致 */
const params = reactive<{
  page: number
  page_size: number
  key_words: string
  lab_id: number | null
}>({
  page: 1,
  page_size: 10,
  key_words: '',
  lab_id: null,
})

/** 新增和编辑共用一个表单，每次打开前重置，避免残留上一次的数据 */
const defaultForm = (): EquipmentForm => ({
  id: null,
  lab_id: null,
  name: '',
  description: '',
  img: '',
  spec: '',
  quantity: 1,
  status: 1,
})

const form = reactive<EquipmentForm>(defaultForm())

const isEdit = computed(() => form.id !== null)

const rules: FormRules<EquipmentForm> = {
  lab_id: [{ required: true, message: '请选择实验室', trigger: 'change' }],
  name: [
    { required: true, message: '请输入设备名称', trigger: 'blur' },
    { max: 50, message: '名称最多 50 个字符', trigger: 'blur' },
  ],
  quantity: [{ required: true, message: '请输入数量', trigger: 'blur' }],
}

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
const MAX_IMAGE_MB = 2

/** 上传前校验类型与体积，返回 false 会中断上传 */
const beforeImageUpload = (rawFile: UploadRawFile): boolean => {
  if (!IMAGE_TYPES.includes(rawFile.type)) {
    ElMessage.error('只能上传 JPG / PNG / GIF / WEBP 图片')
    return false
  }
  if (rawFile.size / 1024 / 1024 > MAX_IMAGE_MB) {
    ElMessage.error(`图片大小不能超过 ${MAX_IMAGE_MB}MB`)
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
    const result = await getEquipmentPageListApi({
      page: params.page,
      page_size: params.page_size,
      // 空字符串会被后端当作「有值」去 like '%%'，这里直接不传
      key_words: params.key_words.trim() || undefined,
      lab_id: params.lab_id ?? undefined,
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

/** 加载实验室下拉选项，page_size 取后端上限 100 */
const loadLabs = async (): Promise<void> => {
  try {
    const result = await getLabPageListApi({ page: 1, page_size: 100 })
    labOptions.value = result.list
  } catch (error) {
    showApiError(error)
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

const handleEdit = (row: EquipmentInfo): void => {
  Object.assign(form, {
    id: row.id,
    lab_id: row.lab_id,
    name: row.name,
    description: row.description ?? '',
    img: row.img ?? '',
    spec: row.spec ?? '',
    quantity: row.quantity,
    status: row.status === 1 ? 1 : 0,
  })
  dialogVisible.value = true
}

/** 弹窗完全打开后清掉上一次留下的校验提示 */
const handleDialogOpened = (): void => {
  void nextTick(() => formRef.value?.clearValidate())
}

const handleDelete = async (row: EquipmentInfo): Promise<void> => {
  try {
    await ElMessageBox.confirm(`确认删除实验室设备 [${row.name}] ？`, '确认删除', {
      type: 'warning',
      confirmButtonText: '确定',
      cancelButtonText: '取消',
    })
  } catch {
    // 用户点了取消
    return
  }

  try {
    await deleteEquipmentApi(row.id)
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

  // lab_id 必填，校验通过后这里一定有值
  if (form.lab_id === null) return

  formLoading.value = true
  try {
    // 空串转成 null，后端会把可选字段清空，避免把 '' 写进数据库
    const payload = {
      lab_id: form.lab_id,
      name: form.name.trim(),
      description: form.description.trim() || null,
      img: form.img || null,
      spec: form.spec.trim() || null,
      quantity: form.quantity,
      status: form.status,
    }
    if (form.id !== null) {
      await updateEquipmentApi(form.id, payload)
    } else {
      await createEquipmentApi(payload)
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

onMounted(() => {
  void loadLabs()
  void load()
})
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

.lab-select {
  width: 200px;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.equipment-form {
  padding: 0 30px 0 10px;
}

.equipment-img {
  border-radius: 6px;
}

.full-width {
  width: 100%;
}

.image-uploader :deep(.el-upload) {
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  transition: var(--el-transition-duration-fast);
}

.image-uploader :deep(.el-upload:hover) {
  border-color: var(--el-color-primary);
}

.equipment-image {
  width: 80px;
  height: 80px;
  display: block;
  object-fit: cover;
}

.image-uploader-icon {
  font-size: 24px;
  color: #8c939d;
  width: 80px;
  height: 80px;
  text-align: center;
  align-items: center;
}
</style>
