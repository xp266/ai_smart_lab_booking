import { createRouter, createWebHistory } from 'vue-router'

import { setUnauthorizedHandler } from '@/api/request'
import { useUserStore } from '@/stores/user'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: () => import('@/layouts/AuthLayout.vue'),
      children: [
        // 根路径由全局守卫判断：未登录进入登录页，已登录进入系统首页
        { path: '', redirect: '/manager/home' },
        { path: 'login', name: 'Login', component: () => import('@/views/Login.vue') },
        { path: 'register', name: 'Register', component: () => import('@/views/Register.vue') },
      ],
    },
    {
      path: '/manager',
      name: 'Layout',
      component: () => import('@/layouts/Layout.vue'),
      children: [
        { path: 'home', name: 'Home', component: () => import('@/views/Home.vue') },
        {
          path: 'lablist',
          name: 'LabList',
          component: () => import('@/views/LabList.vue'),
        },
        {
          path: 'lab-equipment',
          name: 'LabEquipment',
          component: () => import('@/views/LabEquipment.vue'),
        },
        {
          path: 'my-reservation',
          name: 'MyReservation',
          component: () => import('@/views/MyReservation.vue'),
        },
        {
          path: 'ai-chat',
          name: 'AIChat',
          component: () => import('@/views/AIChat.vue'),
        },
        {
          path: 'audit-reservation',
          name: 'AuditReservation',
          component: () => import('@/views/AuditReservation.vue'),
          // 仅管理员可访问，学生直接输地址也会被守卫拦下
          meta: { requiresAdmin: true },
        },
        {
          path: 'ai-usage',
          name: 'AiUsage',
          component: () => import('@/views/AiUsage.vue'),
          // 仅管理员可访问，学生直接输地址也会被守卫拦下
          meta: { requiresAdmin: true },
        },
        {
          path: 'lab',
          name: 'Lab',
          component: () => import('@/views/Lab.vue'),
          // 仅管理员可访问，学生直接输地址也会被守卫拦下
          meta: { requiresAdmin: true },
        },
        {
          path: 'device',
          name: 'Device',
          component: () => import('@/views/Device.vue'),
          // 仅管理员可访问，学生直接输地址也会被守卫拦下
          meta: { requiresAdmin: true },
        },
        {
          path: 'user',
          name: 'User',
          component: () => import('@/views/User.vue'),
          // 仅管理员可访问，学生直接输地址也会被守卫拦下
          meta: { requiresAdmin: true },
        },
        {
          path: 'profile',
          name: 'Profile',
          component: () => import('@/views/Profile.vue'),
        },
        {
          path: 'password',
          name: 'Password',
          component: () => import('@/views/Password.vue'),
        },
      ],
    },
    // 未匹配路由回首页，避免出现空白页
    { path: '/:pathMatch(.*)*', redirect: '/manager/home' },
  ],
})

/** 无需登录即可访问的页面 */
const PUBLIC_PATHS = ['/login', '/register']

router.beforeEach(async (to) => {
  const userStore = useUserStore()
  const isPublic = PUBLIC_PATHS.includes(to.path)

  // 未登录访问受保护页面 -> 跳登录页，并记住来源便于登录后回跳
  if (!userStore.isLoggedIn && !isPublic) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }

  // 已登录时不重复进入登录/注册页
  if (userStore.isLoggedIn && isPublic) {
    return { path: '/manager/home' }
  }

  // 需要管理员权限的页面
  // 后端接口本身也会校验，这里只是避免渲染出无意义的报错页面
  if (to.meta.requiresAdmin) {
    // 本地缓存缺失时先拉一次，避免管理员被误拦
    if (!userStore.user) {
      try {
        await userStore.fetchUserInfo()
      } catch {
        // 401 已由响应拦截器统一跳转登录页
        return false
      }
    }
    if (userStore.user?.role !== 'admin') {
      return { path: '/manager/home' }
    }
  }

  return true
})

// token 失效（后端返回 401）时统一跳登录页
setUnauthorizedHandler(() => {
  const userStore = useUserStore()
  userStore.logout()
  const current = router.currentRoute.value
  if (!PUBLIC_PATHS.includes(current.path)) {
    router.replace({ path: '/login', query: { redirect: current.fullPath } })
  }
})

export default router
