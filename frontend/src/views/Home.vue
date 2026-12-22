<template>
  <div class="home-page">
    <el-card shadow="never" class="welcome-card">
      <div class="welcome-content">
        <div>
          <div class="welcome-title">你好，{{ userStore.displayName || '同学' }}</div>
          <div class="welcome-subtitle">欢迎使用智能实验室预约系统 · 当前身份：{{ roleLabel }}</div>
        </div>
        <el-button type="primary" @click="router.push('/manager/ai-chat')">打开 AI 助手</el-button>
      </div>
    </el-card>

    <el-row :gutter="16">
      <el-col v-for="item in statCards" :key="item.label" :xs="24" :sm="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-label">{{ item.label }}</div>
          <div class="stat-value">{{ item.value }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="section-card">
      <template #header>
        <span class="section-title">系统能做什么</span>
      </template>
      <el-row :gutter="16">
        <el-col v-for="item in features" :key="item.title" :xs="24" :sm="12" :md="8">
          <div class="feature-item">
            <div class="feature-title">{{ item.title }}</div>
            <div class="feature-desc">{{ item.desc }}</div>
          </div>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span class="section-title">快捷入口</span>
      </template>
      <div class="shortcut-list">
        <el-button v-for="item in shortcuts" :key="item.path" @click="router.push(item.path)">
          {{ item.label }}
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { getLabPageListApi } from '@/api/lab'
import { getReservationPageListApi } from '@/api/reservation'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

const labTotal = ref<number | string>('-')
const reservationTotal = ref<number | string>('-')

const isAdmin = computed(() => userStore.user?.role === 'admin')
const roleLabel = computed(() => (isAdmin.value ? '管理员' : '学生'))

const statCards = computed(() => [
  { label: '开放实验室', value: labTotal.value },
  { label: isAdmin.value ? '预约总数' : '我的预约', value: reservationTotal.value },
  { label: 'AI 助手', value: '已接入' },
])

const features = [
  {
    title: '业务预约',
    desc: '实验室 / 设备浏览、提交预约、我的预约与管理员审核。',
  },
  {
    title: '智能助手',
    desc: '基于 LangGraph 的 Agent，支持检索实验室知识库、查询开放实验室与设备信息。',
  },
  {
    title: '流式对话',
    desc: '回答逐字输出，工具调用过程实时可见，预约信息以卡片展示，确认或编辑后提交。',
  },
  {
    title: '会话与流水',
    desc: '对话记录按会话保存，多步模型调用、工具调用、Token 与缓存命中全程可追溯。',
  },
]

const shortcuts = computed(() => {
  const list = [{ label: 'AI 智能助手', path: '/manager/ai-chat' }]
  if (isAdmin.value) {
    list.push(
      { label: '实验室管理', path: '/manager/lab' },
      { label: '设备管理', path: '/manager/device' },
      { label: '用户管理', path: '/manager/user' },
      { label: '预约审核', path: '/manager/audit-reservation' },
      { label: 'AI 用量流水', path: '/manager/ai-usage' },
    )
  } else {
    list.push(
      { label: '实验室列表', path: '/manager/lablist' },
      { label: '我的预约', path: '/manager/my-reservation' },
    )
  }
  return list
})

onMounted(async () => {
  try {
    const result = await getLabPageListApi({ page: 1, page_size: 1, status: 1 })
    labTotal.value = result.total
  } catch {
    labTotal.value = '-'
  }
  try {
    const result = await getReservationPageListApi({ page: 1, page_size: 1 })
    reservationTotal.value = result.total
  } catch {
    reservationTotal.value = '-'
  }
})
</script>

<style scoped>
.welcome-card {
  margin-bottom: 16px;
}

.welcome-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}

.welcome-title {
  font-size: 22px;
  font-weight: 700;
  color: #303133;
}

.welcome-subtitle {
  margin-top: 8px;
  color: #909399;
  font-size: 14px;
}

.stat-card {
  margin-bottom: 16px;
}

.stat-label {
  color: #909399;
  font-size: 13px;
}

.stat-value {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 700;
  color: #303133;
}

.section-card {
  margin-bottom: 16px;
}

.section-title {
  font-weight: 600;
}

.feature-item {
  padding: 8px 4px 16px;
}

.feature-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.feature-desc {
  margin-top: 8px;
  color: #606266;
  font-size: 13px;
  line-height: 1.7;
}

.shortcut-list {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
</style>
