<template>
  <div>
    <el-container class="layout-container">
      <el-header class="layout-header">
        <div class="brand">
          <img class="brand-logo" src="/logo.png" alt="实验室智能预约系统" />
          <span>实验室智能预约系统</span>
        </div>

        <el-dropdown class="user-dropdown" trigger="click" @command="handleCommand">
          <span class="user-trigger">
            <el-avatar :size="32" :src="userStore.user?.avatar ?? undefined">
              {{ avatarText }}
            </el-avatar>
            <span class="user-name">{{ userStore.displayName }}</span>
            <el-icon class="user-arrow"><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile" :icon="User">个人信息</el-dropdown-item>
              <el-dropdown-item command="password" :icon="Lock">修改密码</el-dropdown-item>
              <el-dropdown-item divided command="logout" :icon="SwitchButton">
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-container>
        <el-aside width="200px">
          <el-menu class="layout-menu" router :default-active="route.path">
            <el-menu-item index="/manager/home">
              <el-icon><Menu /></el-icon>
              <span>系统首页</span>
            </el-menu-item>
            <el-menu-item v-if="isStudent" index="/manager/lablist">
              <el-icon><OfficeBuilding /></el-icon>
              <span>实验室列表</span>
            </el-menu-item>
            <el-menu-item v-if="isAdmin" index="/manager/lab">
              <el-icon><House /></el-icon>
              <span>实验室管理</span>
            </el-menu-item>
            <el-menu-item v-if="isAdmin" index="/manager/device">
              <el-icon><Setting /></el-icon>
              <span>设备管理</span>
            </el-menu-item>
            <el-menu-item v-if="isAdmin" index="/manager/user">
              <el-icon><User /></el-icon>
              <span>用户管理</span>
            </el-menu-item>
            <el-menu-item v-if="isStudent" index="/manager/my-reservation">
              <el-icon><Tickets /></el-icon>
              <span>我的预约</span>
            </el-menu-item>
            <el-menu-item v-if="isAdmin" index="/manager/audit-reservation">
              <el-icon><DocumentChecked /></el-icon>
              <span>预约审核</span>
            </el-menu-item>
            <el-menu-item index="/manager/ai-chat">
              <el-icon><ChatDotRound /></el-icon>
              <span>AI 智能助手</span>
            </el-menu-item>
            <el-menu-item v-if="isAdmin" index="/manager/ai-usage">
              <el-icon><DataAnalysis /></el-icon>
              <span>AI 用量流水</span>
            </el-menu-item>
          </el-menu>
        </el-aside>
        <el-main>
          <!-- AI 对话页缓存组件实例，切换菜单再回来仍保持当前会话；刷新页面才会重新开始 -->
          <router-view v-slot="{ Component }">
            <keep-alive include="AIChat">
              <component :is="Component" />
            </keep-alive>
          </router-view>
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup lang="ts">
defineOptions({ name: 'ManagerLayout' })
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown,
  ChatDotRound,
  DataAnalysis,
  DocumentChecked,
  House,
  Lock,
  Menu,
  OfficeBuilding,
  Setting,
  SwitchButton,
  Tickets,
  User,
} from '@element-plus/icons-vue'

import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

/** 头像无图时用姓名首字占位 */
const avatarText = computed(() => userStore.displayName.slice(0, 1))

/** 仅管理员可见管理菜单，非管理员看不到入口 */
const isAdmin = computed(() => userStore.user?.role === 'admin')

/** 学生可见实验室列表菜单，管理员走实验室管理 */
const isStudent = computed(() => userStore.user?.role === 'student')

const handleCommand = async (command: string) => {
  if (command === 'profile') {
    await router.push('/manager/profile')
    return
  }

  if (command === 'password') {
    await router.push('/manager/password')
    return
  }

  if (command !== 'logout') return

  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    // 用户取消
    return
  }

  userStore.logout()
  ElMessage.success('已退出登录')
  await router.replace('/login')
}

// 刷新后仅有本地缓存时，向服务端校验登录态并同步最新信息
onMounted(async () => {
  if (!userStore.isLoggedIn) return
  try {
    await userStore.fetchUserInfo()
  } catch {
    // token 失效已由响应拦截器统一处理跳转，此处无需额外提示
  }
})
</script>

<style scoped>
.layout-container {
  min-height: 100vh;
}

.layout-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background-color: #ffffff;
  border-bottom: 1px solid #e4e7ed;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #000000;
  font-size: 25px;
  font-weight: bold;
}

.brand-logo {
  display: block;
  width: 36px;
  height: 36px;
  object-fit: contain;
}

.user-dropdown {
  cursor: pointer;
}

.user-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 8px;
  border-radius: 4px;
  color: #303133;
  font-size: 14px;
  outline: none;
  transition: background-color 0.2s;
}

.user-trigger:hover {
  background-color: #f5f7fa;
}

.user-name {
  font-weight: 500;
}

.user-arrow {
  color: #909399;
  font-size: 12px;
}

.layout-menu {
  height: 100%;
}
</style>
