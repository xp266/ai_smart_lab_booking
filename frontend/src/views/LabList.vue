<template>
  <div>
    <el-card>
      <template #header>
        <span class="page-title">实验室列表</span>
      </template>

      <div class="search-bar">
        <el-input
          v-model="params.key_words"
          placeholder="请输入名称查询"
          class="search-input"
          clearable
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
      </div>

      <el-row v-loading="loading" :gutter="16">
        <el-col v-for="item in tableData" :key="item.id" :span="6" class="lab-col">
          <el-card shadow="hover">
            <img v-if="item.img" :src="item.img" class="lab-img" alt="" />
            <div v-else class="lab-img-placeholder"></div>
            <div class="lab-name">{{ item.name }}</div>
            <div class="lab-info">位置：{{ item.location || '-' }}</div>
            <div class="lab-info">容量：{{ item.capacity }} 人</div>
            <div class="lab-info">
              开放：{{
                item.open_time && item.close_time ? `${item.open_time} - ${item.close_time}` : '-'
              }}
            </div>
            <div class="lab-actions">
              <el-button class="lab-action" @click="handleViewEquipment(item)">查看设备</el-button>
              <el-button class="lab-action" type="primary" @click="handleReserve(item)">
                预约
              </el-button>
            </div>
          </el-card>
        </el-col>
      </el-row>
      <el-empty v-if="!loading && tableData.length === 0" description="暂无开放的实验室" />

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="params.page"
          v-model:page-size="params.page_size"
          :total="total"
          background
          layout="total, prev, pager, next"
          @current-change="load"
        />
      </div>
    </el-card>

    <reserve-dialog
      v-model:visible="reserveVisible"
      :lab-id="currentLab?.id"
      :lab-name="currentLab?.name"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'

import ReserveDialog from '@/components/ReserveDialog.vue'
import { getLabPageListApi } from '@/api/lab'
import { showApiError } from '@/api/request'
import type { LabInfo } from '@/api/types'

const router = useRouter()

const loading = ref(false)
const tableData = ref<LabInfo[]>([])
const total = ref(0)

/** 预约弹窗状态，currentLab 为空时弹窗不展示实验室信息 */
const reserveVisible = ref(false)
const currentLab = ref<LabInfo | null>(null)

/** 查询条件，学生端只看开放中的实验室 */
const params = reactive({
  page: 1,
  page_size: 10,
  key_words: '',
})

/** 加载当前页数据 */
const load = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getLabPageListApi({
      page: params.page,
      page_size: params.page_size,
      // 空字符串会被后端当作「有值」去 like '%%'，这里直接不传
      key_words: params.key_words.trim() || undefined,
      // 学生端固定只查开放中的实验室，关闭的由管理员在后台维护
      status: 1,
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

/** 查看某个实验室的设备，lab_id 通过路由 query 传给设备页 */
const handleViewEquipment = (lab: LabInfo): void => {
  void router.push({ path: '/manager/lab-equipment', query: { lab_id: lab.id } })
}

/** 打开预约弹窗，只预约实验室，不传设备 */
const handleReserve = (lab: LabInfo): void => {
  currentLab.value = lab
  reserveVisible.value = true
}

onMounted(() => {
  void load()
})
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

.lab-col {
  margin-bottom: 16px;
}

.lab-img {
  display: block;
  width: 100%;
  height: 150px;
  object-fit: cover;
  border-radius: 6px;
}

.lab-img-placeholder {
  width: 100%;
  height: 150px;
  background-color: #f5f7fa;
  border-radius: 6px;
}

.lab-name {
  font-size: 16px;
  font-weight: bold;
  margin-top: 10px;
}

.lab-info {
  font-size: 13px;
  margin-top: 6px;
  color: #666;
}

.lab-actions {
  margin-top: 12px;
  display: flex;
  gap: 8px;
}

.lab-action {
  flex: 1;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
