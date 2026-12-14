<template>
  <div>
    <el-card>
      <template #header>
        <span class="page-title">用户管理</span>
      </template>

      <div class="search-bar">
        <el-input
          v-model="params.key_words"
          placeholder="请输入账号或名称查询"
          class="search-input"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" @click="handleSearch">查询</el-button>
      </div>

      <el-table v-loading="loading" :data="tableData" style="width: 100%">
        <el-table-column prop="username" label="账号" min-width="120" />
        <el-table-column prop="name" label="名称" min-width="100" />
        <el-table-column label="头像" width="90">
          <template #default="{ row }">
            <el-avatar :size="40" :src="row.avatar ?? undefined">
              {{ row.name?.slice(0, 1) ?? '' }}
            </el-avatar>
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column label="手机号" min-width="130">
          <template #default="{ row }">{{ row.phone ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="角色" width="100">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'warning' : 'info'">
              {{ row.role === 'admin' ? '管理员' : '学生' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '正常' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="params.page"
          v-model:page-size="params.page_size"
          :total="total"
          :page-sizes="[10, 20, 50]"
          background
          layout="total, sizes, prev, pager, next"
          @current-change="load"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { showApiError } from '@/api/request'
import { getUserPageListApi } from '@/api/user'
import type { UserInfo } from '@/api/types'

const loading = ref(false)
const tableData = ref<UserInfo[]>([])
const total = ref(0)

/** 查询条件，page_size 与后端参数名保持一致 */
const params = reactive({
  page: 1,
  page_size: 10,
  key_words: '',
})

/** 加载当前页数据 */
const load = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getUserPageListApi({
      page: params.page,
      page_size: params.page_size,
      // 空字符串会被后端当作「有值」去 like '%%'，这里直接不传
      key_words: params.key_words.trim() || undefined,
    })
    tableData.value = result.list
    total.value = result.total
  } catch (error) {
    showApiError(error)
    // 请求失败时清空列表，避免旧数据误导
    tableData.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

/** 搜索时回到第一页，否则可能停留在超出结果的页码 */
const handleSearch = (): void => {
  params.page = 1
  void load()
}

/** 切换每页条数后也要回到第一页 */
const handleSizeChange = (): void => {
  params.page = 1
  void load()
}

onMounted(load)
</script>

<style scoped>
.page-title {
  font-size: 16px;
  font-weight: bold;
}

.search-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.search-input {
  width: 240px;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
