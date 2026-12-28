<template>
  <div>
    <el-card>
      <template #header>
        <span class="page-title">用户管理</span>
      </template>

      <div class="search-bar">
        <el-input
          v-model="params.key_words"
          placeholder="请输入账号或名称查询"
          class="search-input"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
        <el-button type="success" :icon="Plus" @click="handleCreate">新增</el-button>
      </div>

      <el-table v-loading="loading" :data="tableData" style="width: 100%">
        <el-table-column prop="username" label="账号" min-width="120" />
        <el-table-column prop="name" label="名称" min-width="100" />
        <el-table-column label="头像" width="90">
          <template #default="{ row }">
            <el-avatar :size="40" :src="row.avatar ?? undefined">
              {{ row.name?.slice(0, 1) ?? '' }}
            </el-avatar>
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column label="手机号" min-width="130">
          <template #default="{ row }">{{ row.phone ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="角色" width="100">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'warning' : 'info'">
              {{ row.role === 'admin' ? '管理员' : '学生' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '正常' : '禁用' }}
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
      :title="isEdit ? '编辑用户' : '新增用户'"
      width="450px"
      @opened="handleDialogOpened"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px" class="user-form">
        <el-form-item label="账号" prop="username">
          <el-input v-model="form.username" :disabled="isEdit" placeholder="请输入账号" />
        </el-form-item>
        <!-- 编辑时后端不接受密码字段，直接隐藏；隐藏后 Element Plus 也不会校验它 -->
        <el-form-item v-if="!isEdit" label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="请输入密码（至少 6 位）"
          />
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入名称" />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="form.role" class="full-width">
            <el-option label="学生" value="student" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio :value="1">正常</el-radio>
            <el-radio :value="0">禁用</el-radio>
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
defineOptions({ name: 'UserView' })
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'

import { showApiError } from '@/api/request'
import { createUserApi, deleteUserApi, getUserPageListApi, updateUserApi } from '@/api/user'
import type { UserInfo } from '@/api/types'

/** 弹窗表单，id 有值表示编辑，为空表示新增 */
interface UserForm {
  id: number | null
  username: string
  password: string
  name: string
  role: 'student' | 'admin'
  email: string
  phone: string
  status: 0 | 1
}

const loading = ref(false)
const tableData = ref<UserInfo[]>([])
const total = ref(0)

const dialogVisible = ref(false)
const formLoading = ref(false)
const formRef = ref<FormInstance>()

/** 查询条件，page_size 与后端参数名保持一致 */
const params = reactive({
  page: 1,
  page_size: 10,
  key_words: '',
})

/** 新增和编辑共用一个表单，每次打开前重置，避免残留上一次的数据 */
const defaultForm = (): UserForm => ({
  id: null,
  username: '',
  password: '',
  name: '',
  role: 'student',
  email: '',
  phone: '',
  status: 1,
})

const form = reactive<UserForm>(defaultForm())

const isEdit = computed(() => form.id !== null)

const rules: FormRules<UserForm> = {
  username: [
    { required: true, message: '请输入账号', trigger: 'blur' },
    { max: 50, message: '账号最多 50 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 72, message: '密码长度为 6-72 位', trigger: 'blur' },
  ],
  name: [
    { required: true, message: '请输入名称', trigger: 'blur' },
    { max: 50, message: '名称最多 50 个字符', trigger: 'blur' },
  ],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
  email: [
    // 数据库 email 为 NOT NULL，必须必填
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '邮箱格式不正确', trigger: 'blur' },
  ],
  phone: [{ pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }],
}

/** 加载当前页数据 */
const load = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getUserPageListApi({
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

const handleEdit = (row: UserInfo): void => {
  Object.assign(form, {
    id: row.id,
    username: row.username,
    password: '',
    name: row.name,
    role: row.role === 'admin' ? 'admin' : 'student',
    email: row.email,
    phone: row.phone ?? '',
    status: row.status === 1 ? 1 : 0,
  })
  dialogVisible.value = true
}

/** 弹窗完全打开后清掉上一次留下的校验提示 */
const handleDialogOpened = (): void => {
  void nextTick(() => formRef.value?.clearValidate())
}

const handleDelete = async (row: UserInfo): Promise<void> => {
  try {
    await ElMessageBox.confirm(`确认删除用户 [${row.username}] ？`, '确认删除', {
      type: 'warning',
      confirmButtonText: '确定',
      cancelButtonText: '取消',
    })
  } catch {
    // 用户点了取消
    return
  }

  try {
    await deleteUserApi(row.id)
    ElMessage.success('删除用户成功')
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

  formLoading.value = true
  try {
    if (form.id !== null) {
      await updateUserApi(form.id, {
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        role: form.role,
        status: form.status,
      })
    } else {
      await createUserApi({
        username: form.username.trim(),
        password: form.password,
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        role: form.role,
        status: form.status,
      })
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

.user-form {
  padding: 0 30px 0 10px;
}

.full-width {
  width: 100%;
}
</style>
