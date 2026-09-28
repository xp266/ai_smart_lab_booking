<template>
  <div class="auth-page">
    <div class="auth-card">
      <h1 class="auth-title">实验室预约系统</h1>
      <p class="auth-subtitle">基于Agent智能预约系统</p>

      <el-form :model="form" size="large">
        <el-form-item>
          <el-input v-model="form.username" placeholder="请输入用户名" :prefix-icon="User" clearable />
        </el-form-item>
        <el-form-item>
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            :prefix-icon="Lock"
            show-password
          />
        </el-form-item>
        <el-form-item>
          <!-- 登录逻辑待接入：校验表单后调用登录接口 -->
          <el-button type="primary" class="auth-submit">登录</el-button>
        </el-form-item>
      </el-form>

      <div class="auth-footer">
        <span>还没有账号？</span>
        <router-link class="auth-link" to="/register">注册</router-link>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive } from 'vue'
import { Lock, User } from '@element-plus/icons-vue'
import '@/assets/auth.css'

const form = reactive({
  username: '',
  password: '',
})
</script>
