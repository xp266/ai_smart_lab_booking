import { createRouter, createWebHistory } from 'vue-router'

import { setUnauthorizedHandler } from '@/api/request'
import { useUserStore } from '@/stores/user'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: '/manager/home' },
    { path: '/login', name: 'Login', component: () => import('@/views/Login.vue') },
    { path: '/register', name: 'Register', component: () => import('@/views/Register.vue') },
    {
      path: '/manager',
      name: 'Layout',
      component: () => import('@/layouts/Layout.vue'),
      children: [
        { path: 'home', name: 'Home', component: () => import('@/views/Home.vue') },
        { path: 'lab', name: 'Lab', component: () => import('@/views/Lab.vue') },
        { path: 'device', name: 'Device', component: () => import('@/views/Device.vue') },
        { path: 'user', name: 'User', component: () => import('@/views/User.vue') },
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

router.beforeEach((to) => {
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
