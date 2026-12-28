<template>
  <div class="auth-card">
    <div class="auth-brand">
      <img class="auth-logo" src="/logo.png" alt="实验室智能预约系统" />
    </div>
    <h1 class="auth-title">注册账号</h1>
    <p class="auth-subtitle">创建账号以使用实验室预约系统</p>

    <el-form ref="formRef" :model="form" :rules="rules" size="large" @keyup.enter="handleSubmit">
      <el-form-item prop="username">
        <el-input
          v-model="form.username"
          placeholder="请输入用户名"
          :prefix-icon="User"
          clearable
        />
      </el-form-item>
      <el-form-item prop="name">
        <el-input v-model="form.name" placeholder="请输入姓名" :prefix-icon="Postcard" clearable />
      </el-form-item>
      <el-form-item prop="email">
        <el-input v-model="form.email" placeholder="请输入邮箱" :prefix-icon="Message" clearable />
      </el-form-item>
      <el-form-item prop="password">
        <el-input
          v-model="form.password"
          type="password"
          placeholder="请输入密码"
          :prefix-icon="Lock"
          show-password
        />
      </el-form-item>
      <el-form-item prop="confirmPassword">
        <el-input
          v-model="form.confirmPassword"
          type="password"
          placeholder="请再次输入密码"
          :prefix-icon="Lock"
          show-password
        />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" class="auth-submit" :loading="loading" @click="handleSubmit">
          注册
        </el-button>
      </el-form-item>
    </el-form>

    <div class="auth-footer">
      <span>已有账号？</span>
      <router-link class="auth-link" to="/login">去登录</router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'RegisterView' })
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Lock, Message, Postcard, User } from '@element-plus/icons-vue'

import { showApiError } from '@/api/request'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
/** 提交过一次后才启用即时校验，避免刚点进输入框就一片红字 */
const submitted = ref(false)

const form = reactive({
  username: '',
  name: '',
  email: '',
  password: '',
  confirmPassword: '',
})

// 与后端 RegisterRequest 的约束保持一致
const USERNAME_PATTERN = /^[a-zA-Z0-9_]+$/
const MAX_PASSWORD_BYTES = 72
const byteLength = (value: string): number => new TextEncoder().encode(value).length

/** 空值不在此处报错：仅在内容非空时校验格式，必填交给提交时统一提示 */
const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'submit' },
    { min: 3, max: 50, message: '用户名长度为 3-50 个字符', trigger: 'blur' },
    { pattern: USERNAME_PATTERN, message: '用户名只能包含字母、数字和下划线', trigger: 'blur' },
  ],
  name: [
    { required: true, message: '请输入姓名', trigger: 'submit' },
    { max: 50, message: '姓名最多 50 个字符', trigger: 'blur' },
  ],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'submit' },
    { type: 'email', message: '邮箱格式不正确', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'submit' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
    {
      validator: (_rule, value: string, callback) => {
        if (value && byteLength(value) > MAX_PASSWORD_BYTES) {
          callback(new Error(`密码过长，最多 ${MAX_PASSWORD_BYTES} 字节`))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'submit' },
    {
      validator: (_rule, value: string, callback) => {
        // 留空交由 required 提示，避免两个提示互相覆盖
        if (!value || value === form.password) {
          callback()
          return
        }
        callback(new Error('两次输入的密码不一致'))
      },
      trigger: 'blur',
    },
  ],
}

const handleSubmit = async () => {
  if (!formRef.value || loading.value) return

  // 首次提交时才让必填项参与校验
  submitted.value = true
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await userStore.register({
      username: form.username,
      password: form.password,
      name: form.name,
      email: form.email,
    })
    ElMessage.success('注册成功')
    await router.replace('/manager/home')
  } catch (error) {
    showApiError(error)
  } finally {
    loading.value = false
  }
}
</script>
