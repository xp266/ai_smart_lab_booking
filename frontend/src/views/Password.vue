<template>
  <div class="password-page">
    <el-card>
      <template #header>
        <span class="password-title">修改密码</span>
      </template>

      <el-form
        ref="formRef"
        v-loading="submitting"
        :model="form"
        :rules="rules"
        label-width="80px"
        class="password-form"
        @keyup.enter="handleSubmit"
      >
        <el-form-item label="原密码" prop="oldPassword">
          <el-input
            v-model="form.oldPassword"
            type="password"
            show-password
            placeholder="请输入原密码"
          />
        </el-form-item>

        <el-form-item label="新密码" prop="newPassword">
          <el-input
            v-model="form.newPassword"
            type="password"
            show-password
            placeholder="请输入新密码"
          />
        </el-form-item>

        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            show-password
            placeholder="请再次输入新密码"
          />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">确认修改</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'PasswordView' })
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'

import { showApiError } from '@/api/request'
import { updatePasswordApi } from '@/api/user'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const submitting = ref(false)

const form = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})

/** 与后端 bcrypt 的 72 字节上限保持一致，中文密码按 UTF-8 字节数计算 */
const MAX_PASSWORD_BYTES = 72
const byteLength = (value: string): number => new TextEncoder().encode(value).length

const rules: FormRules = {
  oldPassword: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '新密码至少 6 位', trigger: 'blur' },
    {
      validator: (_rule, value: string, callback) => {
        if (value && byteLength(value) > MAX_PASSWORD_BYTES) {
          callback(new Error(`新密码过长，最多 ${MAX_PASSWORD_BYTES} 字节`))
          return
        }
        // 前端先拦一次，避免白跑一趟请求
        if (value && form.oldPassword && value === form.oldPassword) {
          callback(new Error('新密码不能与原密码相同'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value: string, callback) => {
        // 留空交由 required 提示，避免两个提示互相覆盖
        if (!value || value === form.newPassword) {
          callback()
          return
        }
        callback(new Error('两次输入的密码不一致'))
      },
      trigger: 'blur',
    },
  ],
}

const handleSubmit = async (): Promise<void> => {
  if (!formRef.value || submitting.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    await updatePasswordApi({
      old_password: form.oldPassword,
      new_password: form.newPassword,
    })
    ElMessage.success('密码修改成功，请重新登录')
    // 旧 token 仍然有效，但密码已变，统一退出让用户用新密码登录
    userStore.logout()
    await router.replace('/login')
  } catch (error) {
    showApiError(error)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.password-page {
  width: 40%;
  min-width: 420px;
}

.password-title {
  font-size: 16px;
  font-weight: bold;
}

.password-form {
  padding-right: 50px;
}
</style>
