<template>
  <div class="profile-page">
    <el-card>
      <template #header>
        <span class="profile-title">个人信息</span>
      </template>

      <el-form
        ref="formRef"
        v-loading="loading"
        :model="form"
        :rules="rules"
        label-width="80px"
        class="profile-form"
      >
        <el-form-item label="头像">
          <el-upload
            class="avatar-uploader"
            :http-request="handleFileUpload"
            :before-upload="beforeAvatarUpload"
            :show-file-list="false"
            :disabled="loading || submitting"
            accept="image/jpeg,image/png,image/gif,image/webp"
          >
            <img v-if="form.avatar" :src="form.avatar" class="avatar" alt="头像" />
            <el-icon v-else class="avatar-uploader-icon"><Plus /></el-icon>
          </el-upload>
        </el-form-item>

        <el-form-item label="账号">
          <el-input v-model="form.username" disabled placeholder="请输入账号" />
        </el-form-item>

        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入名称" clearable />
        </el-form-item>

        <el-form-item label="角色">
          <el-input :model-value="roleLabel" disabled />
        </el-form-item>

        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="请输入邮箱" clearable />
        </el-form-item>

        <el-form-item label="手机号" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入手机号" clearable />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">保存修改</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'ProfileView' })
import { computed, onMounted, reactive, ref } from 'vue'
import {
  ElMessage,
  type FormInstance,
  type FormRules,
  type UploadRawFile,
  type UploadRequestOptions,
} from 'element-plus'
import { Plus } from '@element-plus/icons-vue'

import { uploadFileApi } from '@/api/file'
import { showApiError } from '@/api/request'
import { getUserInfoApi, updateUserInfoApi } from '@/api/user'
import type { UpdateUserPayload } from '@/api/types'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const submitting = ref(false)

/** 表单里统一用空串，提交时再把空串转回 null，避免把 '' 写进数据库 */
const form = reactive({
  username: '',
  name: '',
  role: '',
  email: '',
  phone: '',
  avatar: '',
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  // User 表 email 为 NOT NULL，留空会触发数据库异常，必须必填
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '邮箱格式不正确', trigger: 'blur' },
  ],
  phone: [{ pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }],
}

/** 角色只读展示，转成中文 */
const roleLabel = computed(() => {
  if (form.role === 'admin') return '管理员'
  if (form.role === 'student') return '学生'
  return '未知角色'
})

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
const MAX_AVATAR_MB = 2

/** 上传前校验类型与体积，返回 false 会中断上传 */
const beforeAvatarUpload = (rawFile: UploadRawFile): boolean => {
  if (!IMAGE_TYPES.includes(rawFile.type)) {
    ElMessage.error('只能上传 JPG / PNG / GIF / WEBP 图片')
    return false
  }
  if (rawFile.size / 1024 / 1024 > MAX_AVATAR_MB) {
    ElMessage.error(`图片大小不能超过 ${MAX_AVATAR_MB}MB`)
    return false
  }
  return true
}

/**
 * 自定义上传：不走 el-upload 默认的 action，而是复用项目统一的 axios 实例，
 * 这样能自动携带 Authorization 头，并复用统一的错误提示。
 */
const handleFileUpload = async (options: UploadRequestOptions): Promise<void> => {
  try {
    const result = await uploadFileApi(options.file)
    form.avatar = result.url
    ElMessage.success('头像已上传，点击「保存修改」后生效')
  } catch (error) {
    showApiError(error)
    throw error
  }
}

/** 拉取当前登录用户信息并填充表单 */
const loadUserInfo = async (): Promise<void> => {
  loading.value = true
  try {
    const info = await getUserInfoApi()
    form.username = info.username
    form.name = info.name
    form.role = info.role
    form.email = info.email
    form.phone = info.phone ?? ''
    form.avatar = info.avatar ?? ''
  } catch (error) {
    showApiError(error)
  } finally {
    loading.value = false
  }
}

const handleSubmit = async (): Promise<void> => {
  if (!formRef.value || submitting.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const payload: UpdateUserPayload = {
    name: form.name.trim(),
    email: form.email.trim(),
    phone: form.phone.trim() || null,
    avatar: form.avatar || null,
  }

  submitting.value = true
  try {
    const updated = await updateUserInfoApi(payload)
    // 同步到全局 store，顶栏头像和名称会立即更新
    userStore.updateUser(updated)
    ElMessage.success('更新成功')
  } catch (error) {
    showApiError(error)
  } finally {
    submitting.value = false
  }
}

onMounted(loadUserInfo)
</script>

<style scoped>
.profile-page {
  width: 40%;
  min-width: 420px;
}

.profile-title {
  font-size: 16px;
  font-weight: bold;
}

.profile-form {
  padding-right: 50px;
}

.avatar-uploader :deep(.el-upload) {
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  transition: var(--el-transition-duration-fast);
}

.avatar-uploader :deep(.el-upload:hover) {
  border-color: var(--el-color-primary);
}

.avatar {
  width: 130px;
  height: 130px;
  display: block;
  object-fit: cover;
}

.avatar-uploader-icon {
  font-size: 28px;
  color: #8c939d;
  width: 130px;
  height: 130px;
  text-align: center;
  align-items: center;
}
</style>
