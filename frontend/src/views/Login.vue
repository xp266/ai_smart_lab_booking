<template>
  <div class="auth-card">
    <div class="auth-brand">
      <img class="auth-logo" src="/logo.png" alt="实验室智能预约系统" />
    </div>
    <h1 class="auth-title">实验室预约系统</h1>
    <p class="auth-subtitle">基于 Agent 的智能预约系统</p>

    <el-form ref="formRef" :model="form" :rules="rules" size="large" @keyup.enter="handleSubmit">
      <el-form-item prop="account">
        <el-input
          v-model="form.account"
          placeholder="请输入用户名或邮箱"
          :prefix-icon="User"
          clearable
        />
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
      <el-form-item>
        <el-button type="primary" class="auth-submit" :loading="loading" @click="handleSubmit">
          登录
        </el-button>
      </el-form-item>
    </el-form>

    <div class="auth-footer">
      <span>还没有账号？</span>
      <router-link class="auth-link" to="/register">立即注册</router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'LoginView' })
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'

import { showApiError } from '@/api/request'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const loading = ref(false)

const form = reactive({
  account: '',
  password: '',
})

// 必填项在提交时统一提示，避免刚聚焦就报红
const rules: FormRules = {
  account: [{ required: true, message: '请输入用户名或邮箱', trigger: 'submit' }],
  password: [{ required: true, message: '请输入密码', trigger: 'submit' }],
}

const handleSubmit = async () => {
  if (!formRef.value || loading.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await userStore.login({ account: form.account, password: form.password })
    ElMessage.success('登录成功')
    // 优先回跳被拦截的页面
    const redirect = route.query.redirect
    await router.replace(typeof redirect === 'string' ? redirect : '/manager/home')
  } catch (error) {
    showApiError(error)
  } finally {
    loading.value = false
  }
}
</script>
