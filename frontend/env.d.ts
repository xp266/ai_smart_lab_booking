/// <reference types="vite/client" />

import 'vue-router'

declare module 'vue-router' {
  interface RouteMeta {
    /** 标记该页面仅管理员可访问 */
    requiresAdmin?: boolean
  }
}
