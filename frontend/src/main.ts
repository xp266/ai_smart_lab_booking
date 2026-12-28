import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import './assets/global.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)
// 使用中文语言包，日期面板、分页等内置文案统一为中文
app.use(ElementPlus, { locale: zhCn })

app.mount('#app')
