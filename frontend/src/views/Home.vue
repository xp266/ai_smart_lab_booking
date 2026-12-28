<template>
  <div class="home-page">
    <section class="hero-banner">
      <div class="hero-content">
        <div class="hero-eyebrow">实验室智能预约系统</div>
        <h2 class="hero-title">{{ greeting }}，{{ userStore.displayName || '同学' }}</h2>
        <p class="hero-desc">{{ heroDesc }}</p>
        <div class="hero-actions">
          <el-button
            type="primary"
            size="large"
            :icon="ChatDotRound"
            @click="go('/manager/ai-chat')"
          >
            打开 AI 助手
          </el-button>
          <el-button size="large" @click="go(primaryPath)">{{ primaryLabel }}</el-button>
        </div>
      </div>
      <div class="hero-side">
        <span class="hero-chip">{{ todayText }}</span>
        <span class="hero-chip hero-chip-role">{{ roleLabel }}</span>
      </div>
      <span class="hero-orb hero-orb-one" aria-hidden="true"></span>
      <span class="hero-orb hero-orb-two" aria-hidden="true"></span>
    </section>

    <div class="stat-grid">
      <button
        v-for="item in statCards"
        :key="item.label"
        type="button"
        class="stat-card"
        @click="go(item.path)"
      >
        <span class="stat-icon" :class="`stat-icon-${item.tone}`">
          <el-icon><component :is="item.icon" /></el-icon>
        </span>
        <span class="stat-info">
          <span class="stat-value">{{ item.value }}</span>
          <span class="stat-label">{{ item.label }}</span>
        </span>
      </button>
    </div>

    <div class="content-grid">
      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">{{ isAdmin ? '最近预约' : '我的最近预约' }}</div>
            <div class="panel-subtitle">
              {{ isAdmin ? '最新的预约申请与审核状态' : '查看最近的预约进度' }}
            </div>
          </div>
          <el-button link type="primary" @click="go(recentMorePath)">查看全部</el-button>
        </div>

        <div v-loading="loading" class="recent-list">
          <div
            v-for="item in recentReservations"
            :key="item.id"
            class="recent-item"
            role="button"
            tabindex="0"
            @click="openReservation(item.id)"
            @keydown.enter="openReservation(item.id)"
            @keydown.space.prevent="openReservation(item.id)"
          >
            <div class="recent-main">
              <div class="recent-title">
                {{ item.lab_name || '实验室' }}
                <span v-if="item.equipment_name" class="recent-equipment">
                  · {{ item.equipment_name }}
                </span>
              </div>
              <div class="recent-meta">
                <span>{{ item.date }} {{ item.start_time }}-{{ item.end_time }}</span>
                <span v-if="isAdmin">{{ item.user_name || '-' }}</span>
              </div>
            </div>
            <el-tag :type="statusType(item.status)">{{ statusText(item.status) }}</el-tag>
          </div>
          <el-empty
            v-if="!loading && recentReservations.length === 0"
            description="暂无预约记录"
            :image-size="72"
          />
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">快捷入口</div>
            <div class="panel-subtitle">常用功能一键直达</div>
          </div>
        </div>
        <div class="shortcut-grid" :class="{ 'shortcut-grid-single': !isAdmin }">
          <button
            v-for="item in shortcuts"
            :key="item.path"
            type="button"
            class="shortcut-item"
            @click="go(item.path)"
          >
            <span class="shortcut-icon" :class="`stat-icon-${item.tone}`">
              <el-icon><component :is="item.icon" /></el-icon>
            </span>
            <span class="shortcut-text">
              <span class="shortcut-label">{{ item.label }}</span>
              <span class="shortcut-desc">{{ item.desc }}</span>
            </span>
          </button>
        </div>
      </section>
    </div>
    <ReservationDetailDialog
      v-model:visible="detailVisible"
      :reservation-id="selectedReservationId"
    />
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'HomeView' })
import { computed, markRaw, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  Calendar,
  ChatDotRound,
  Clock,
  DataAnalysis,
  DocumentChecked,
  House,
  Monitor,
  OfficeBuilding,
  Setting,
  User,
} from '@element-plus/icons-vue'

import { getEquipmentPageListApi } from '@/api/equipment'
import { getLabPageListApi } from '@/api/lab'
import { getReservationPageListApi } from '@/api/reservation'
import type { ReservationInfo } from '@/api/types'
import { getUserPageListApi } from '@/api/user'
import ReservationDetailDialog from '@/components/ReservationDetailDialog.vue'
import { useUserStore } from '@/stores/user'

type TagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

const STATUS_TYPE: Record<number, TagType> = {
  0: 'warning',
  1: 'success',
  2: 'danger',
  3: 'info',
}

const STATUS_TEXT: Record<number, string> = {
  0: '待审核',
  1: '已通过',
  2: '已拒绝',
  3: '已取消',
}

const statusType = (status: number): TagType => STATUS_TYPE[status] ?? 'info'
const statusText = (status: number): string => STATUS_TEXT[status] ?? '-'

const router = useRouter()
const userStore = useUserStore()

const loading = ref(true)
const labTotal = ref<number | string>('-')
const equipmentTotal = ref<number | string>('-')
const reservationTotal = ref<number | string>('-')
const pendingTotal = ref<number | string>('-')
const userTotal = ref<number | string>('-')
const recentReservations = ref<ReservationInfo[]>([])
const detailVisible = ref(false)
const selectedReservationId = ref<number | null>(null)
const openReservation = (id: number): void => {
  selectedReservationId.value = id
  detailVisible.value = true
}

const isAdmin = computed(() => userStore.user?.role === 'admin')
const roleLabel = computed(() => (isAdmin.value ? '管理员' : '学生'))

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

// 只展示月日和星期，避免日期过长挤压问候语
const todayText = (() => {
  const now = new Date()
  const weekday = new Intl.DateTimeFormat('zh-CN', { weekday: 'long' }).format(now)
  return `${now.getMonth() + 1}月${now.getDate()}日 ${weekday}`
})()

const heroDesc = computed(() => {
  if (!isAdmin.value) {
    return '需要预约实验室或设备？可以直接浏览开放实验室，也可以让 AI 助手协助完成预约。'
  }
  if (loading.value || typeof pendingTotal.value !== 'number') {
    return '在这里查看预约审核进度，或进入 AI 助手查询实验室与设备信息。'
  }
  return pendingTotal.value > 0
    ? `当前有 ${pendingTotal.value} 条预约等待审核，建议尽快处理。`
    : '当前没有待审核的预约，可随时进入 AI 助手查询实验室与设备信息。'
})

const primaryPath = computed(() =>
  isAdmin.value ? '/manager/audit-reservation' : '/manager/lablist',
)
const primaryLabel = computed(() => (isAdmin.value ? '进入预约审核' : '浏览实验室'))
const recentMorePath = computed(() =>
  isAdmin.value ? '/manager/audit-reservation' : '/manager/my-reservation',
)

const statCards = computed(() => {
  if (isAdmin.value) {
    return [
      {
        label: '开放实验室',
        value: labTotal.value,
        path: '/manager/lab',
        icon: markRaw(OfficeBuilding),
        tone: 'blue',
      },
      {
        label: '待审核预约',
        value: pendingTotal.value,
        path: '/manager/audit-reservation',
        icon: markRaw(DocumentChecked),
        tone: 'orange',
      },
      {
        label: '设备总数',
        value: equipmentTotal.value,
        path: '/manager/device',
        icon: markRaw(Monitor),
        tone: 'purple',
      },
      {
        label: '注册用户',
        value: userTotal.value,
        path: '/manager/user',
        icon: markRaw(User),
        tone: 'green',
      },
    ]
  }
  return [
    {
      label: '开放实验室',
      value: labTotal.value,
      path: '/manager/lablist',
      icon: markRaw(OfficeBuilding),
      tone: 'blue',
    },
    {
      label: '我的预约',
      value: reservationTotal.value,
      path: '/manager/my-reservation',
      icon: markRaw(Calendar),
      tone: 'purple',
    },
    {
      label: '待审核',
      value: pendingTotal.value,
      path: '/manager/my-reservation',
      icon: markRaw(Clock),
      tone: 'orange',
    },
    {
      label: '平台设备',
      value: equipmentTotal.value,
      path: '/manager/lablist',
      icon: markRaw(Monitor),
      tone: 'green',
    },
  ]
})

const shortcuts = computed(() => {
  if (isAdmin.value) {
    return [
      {
        label: 'AI 智能助手',
        desc: '对话式预约与问答',
        path: '/manager/ai-chat',
        icon: markRaw(ChatDotRound),
        tone: 'blue',
      },
      {
        label: '预约审核',
        desc: '审批学生预约申请',
        path: '/manager/audit-reservation',
        icon: markRaw(DocumentChecked),
        tone: 'orange',
      },
      {
        label: '实验室管理',
        desc: '维护实验室信息',
        path: '/manager/lab',
        icon: markRaw(House),
        tone: 'purple',
      },
      {
        label: '设备管理',
        desc: '维护设备与状态',
        path: '/manager/device',
        icon: markRaw(Setting),
        tone: 'green',
      },
      {
        label: '用户管理',
        desc: '管理账号与权限',
        path: '/manager/user',
        icon: markRaw(User),
        tone: 'blue',
      },
      {
        label: 'AI 用量流水',
        desc: '查看调用与用量',
        path: '/manager/ai-usage',
        icon: markRaw(DataAnalysis),
        tone: 'purple',
      },
    ]
  }
  return [
    {
      label: 'AI 智能助手',
      desc: '询问规则、生成预约卡片',
      path: '/manager/ai-chat',
      icon: markRaw(ChatDotRound),
      tone: 'blue',
    },
    {
      label: '实验室列表',
      desc: '浏览开放实验室与设备',
      path: '/manager/lablist',
      icon: markRaw(OfficeBuilding),
      tone: 'purple',
    },
    {
      label: '我的预约',
      desc: '查看进度、取消待审核',
      path: '/manager/my-reservation',
      icon: markRaw(Calendar),
      tone: 'orange',
    },
  ]
})

const go = (path: string): void => {
  void router.push(path)
}

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const [labs, equipments, pending, recent, users] = await Promise.allSettled([
      getLabPageListApi({ page: 1, page_size: 1, status: 1 }),
      getEquipmentPageListApi({ page: 1, page_size: 1 }),
      getReservationPageListApi({ page: 1, page_size: 1, status: 0 }),
      getReservationPageListApi({ page: 1, page_size: 5 }),
      isAdmin.value ? getUserPageListApi({ page: 1, page_size: 1 }) : Promise.resolve(null),
    ] as const)

    labTotal.value = labs.status === 'fulfilled' ? labs.value.total : '-'
    equipmentTotal.value = equipments.status === 'fulfilled' ? equipments.value.total : '-'
    pendingTotal.value = pending.status === 'fulfilled' ? pending.value.total : '-'
    if (recent.status === 'fulfilled') {
      recentReservations.value = recent.value.list
      reservationTotal.value = recent.value.total
    } else {
      recentReservations.value = []
      reservationTotal.value = '-'
    }
    userTotal.value = users.status === 'fulfilled' && users.value ? users.value.total : '-'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  // 缓存缺少用户信息时先补齐角色，避免管理员被当成学生渲染
  if (!userStore.user) {
    try {
      await userStore.fetchUserInfo()
    } catch {
      // 登录失效由响应拦截器统一跳转，这里继续执行以渲染兜底数据
    }
  }
  await load()
})
</script>

<style scoped>
.recent-item[role='button'] {
  cursor: pointer;
}

.recent-item[role='button']:hover,
.recent-item[role='button']:focus-visible {
  background: var(--el-fill-color-light);
  outline: 2px solid var(--el-color-primary-light-5);
  outline-offset: 2px;
}

.home-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-banner {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  padding: 28px 32px;
  overflow: hidden;
  border: 1px solid #e3ecfa;
  border-radius: 16px;
  background:
    radial-gradient(520px 240px at 88% 12%, rgba(64, 158, 255, 0.16), transparent 70%),
    radial-gradient(420px 220px at 68% 112%, rgba(124, 139, 255, 0.12), transparent 70%),
    linear-gradient(120deg, #f2f7ff 0%, #f8fbff 56%, #f1f4ff 100%);
}

.hero-content {
  position: relative;
  z-index: 1;
  min-width: 0;
}

.hero-eyebrow {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(64, 158, 255, 0.12);
  color: #2f7df6;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 1px;
}

.hero-title {
  margin: 14px 0 0;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 0.5px;
  color: #1f2d3d;
}

.hero-desc {
  margin: 10px 0 0;
  max-width: 560px;
  font-size: 14px;
  line-height: 1.7;
  color: #64748b;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 20px;
}

.hero-side {
  position: relative;
  z-index: 1;
  display: flex;
  flex-shrink: 0;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
}

.hero-chip {
  display: inline-flex;
  align-items: center;
  padding: 5px 12px;
  border: 1px solid #e1ebfa;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.8);
  color: #5b6b82;
  font-size: 12px;
  white-space: nowrap;
}

.hero-chip-role {
  border-color: #cfe2ff;
  background: rgba(236, 245, 255, 0.92);
  color: #2f7df6;
  font-weight: 600;
}

.hero-orb {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.hero-orb-one {
  top: -70px;
  right: 14%;
  width: 170px;
  height: 170px;
  background: radial-gradient(circle at 35% 35%, rgba(108, 177, 255, 0.32), rgba(108, 177, 255, 0));
}

.hero-orb-two {
  right: -50px;
  bottom: -100px;
  width: 240px;
  height: 240px;
  background: radial-gradient(circle at 40% 40%, rgba(143, 155, 255, 0.26), rgba(143, 155, 255, 0));
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  padding: 18px 20px;
  box-sizing: border-box;
  border: 1px solid #e7edf5;
  border-radius: 12px;
  background: #ffffff;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
}

.stat-card:hover {
  border-color: #cfe0fa;
  box-shadow: 0 8px 20px rgba(31, 65, 118, 0.08);
  transform: translateY(-2px);
}

.stat-card:focus-visible,
.shortcut-item:focus-visible {
  outline: 2px solid #409eff;
  outline-offset: 2px;
}

.stat-icon,
.shortcut-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 12px;
}

.stat-icon {
  width: 44px;
  height: 44px;
  font-size: 20px;
}

.stat-icon-blue {
  background: #ecf5ff;
  color: #3a8ee6;
}

.stat-icon-orange {
  background: #fdf3e5;
  color: #e6a23c;
}

.stat-icon-purple {
  background: #eff0ff;
  color: #6c7bff;
}

.stat-icon-green {
  background: #eef9e8;
  color: #5daf34;
}

.stat-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.stat-value {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.2;
  color: #1f2d3d;
  font-variant-numeric: tabular-nums;
}

.stat-label {
  margin-top: 4px;
  font-size: 13px;
  color: #8c97a8;
}

.content-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.panel {
  padding: 20px 22px;
  border: 1px solid #e7edf5;
  border-radius: 12px;
  background: #ffffff;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.panel-title {
  font-size: 15px;
  font-weight: 700;
  color: #1f2d3d;
}

.panel-subtitle {
  margin-top: 4px;
  font-size: 12px;
  color: #a0aab8;
}

.recent-list {
  min-height: 140px;
}

.recent-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 0;
  border-bottom: 1px solid #f0f3f8;
}

.recent-item:last-child {
  padding-bottom: 2px;
  border-bottom: none;
}

.recent-main {
  min-width: 0;
}

.recent-title {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.recent-equipment {
  font-weight: 400;
  color: #7b8698;
}

.recent-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 5px;
  font-size: 12px;
  color: #9aa5b5;
  font-variant-numeric: tabular-nums;
}

.recent-item .el-tag {
  flex-shrink: 0;
}

.shortcut-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.shortcut-grid-single {
  grid-template-columns: 1fr;
}

.shortcut-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border: 1px solid #eef2f8;
  border-radius: 10px;
  background: #fbfcfe;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}

.shortcut-item:hover {
  border-color: #cfe0fa;
  background: #ffffff;
  box-shadow: 0 4px 14px rgba(31, 65, 118, 0.06);
}

.shortcut-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  font-size: 17px;
}

.shortcut-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.shortcut-label {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.shortcut-desc {
  overflow: hidden;
  font-size: 12px;
  line-height: 1.4;
  color: #9aa5b5;
  white-space: nowrap;
  text-overflow: ellipsis;
}

@media (max-width: 1100px) {
  .content-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .hero-banner {
    flex-direction: column;
    padding: 22px 20px;
  }

  .hero-side {
    flex-direction: row;
    align-items: center;
  }

  .hero-title {
    font-size: 22px;
  }

  .shortcut-grid {
    grid-template-columns: 1fr;
  }
}
</style>
