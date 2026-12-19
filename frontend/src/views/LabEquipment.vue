<template>
  <div>
    <el-card>
      <template #header>
        <div class="card-header">
          <span class="page-title">{{ lab?.name || '实验室' }}设备列表</span>
          <div>
            <el-button type="primary" @click="handleReserveLab">预约实验室</el-button>
            <el-button @click="goBack">返回实验室列表</el-button>
          </div>
        </div>
      </template>

      <div v-if="lab" class="lab-info">
        <div class="lab-description">简介：{{ lab.description || '-' }}</div>
        <div>
          位置：{{ lab.location || '-' }}
          <span class="divider">|</span>
          容纳 {{ lab.capacity }} 人
          <span class="divider">|</span>
          开放：{{ openTimeText }}
        </div>
      </div>

      <el-table v-loading="loading" :data="tableData" style="width: 100%">
        <el-table-column label="图片" width="100">
          <template #default="{ row }">
            <div class="equipment-img-cell">
              <el-image
                v-if="row.img"
                class="equipment-img"
                :src="row.img"
                :preview-src-list="[row.img]"
                :preview-teleported="true"
                fit="cover"
                alt=""
              />
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="设备名称" />
        <el-table-column label="型号规格">
          <template #default="{ row }">{{ row.spec ?? '-' }}</template>
        </el-table-column>
        <el-table-column prop="quantity" label="数量" width="80" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '正常' : '维修' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button
              :disabled="!row.status"
              type="primary"
              text
              bg
              @click="handleReserveEquipment(row)"
            >
              预约
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="params.page"
          v-model:page-size="params.page_size"
          :total="total"
          background
          layout="total, prev, pager, next"
          @current-change="loadEquipment"
        />
      </div>
    </el-card>

    <reserve-dialog
      v-model:visible="reserveVisible"
      :lab-id="lab?.id"
      :lab-name="lab?.name"
      :equipment-id="currentEquipment?.id"
      :equipment-name="currentEquipment?.name"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import ReserveDialog from '@/components/ReserveDialog.vue'
import { getEquipmentPageListApi } from '@/api/equipment'
import { getLabApi } from '@/api/lab'
import { showApiError } from '@/api/request'
import type { EquipmentInfo, LabInfo } from '@/api/types'

const route = useRoute()
const router = useRouter()

const lab = ref<LabInfo | null>(null)
const loading = ref(false)
const tableData = ref<EquipmentInfo[]>([])
const total = ref(0)

/** 预约弹窗状态，currentEquipment 为空表示只预约实验室 */
const reserveVisible = ref(false)
const currentEquipment = ref<EquipmentInfo | null>(null)

// 路由 query 里都是字符串，转成数字；无效值统一按缺少条件处理
const rawLabId = Number(route.query.lab_id)
const labId = Number.isInteger(rawLabId) && rawLabId > 0 ? rawLabId : null

const params = reactive({
  page: 1,
  page_size: 10,
})

const openTimeText = computed(() =>
  lab.value?.open_time && lab.value?.close_time
    ? `${lab.value.open_time} - ${lab.value.close_time}`
    : '-',
)

/** 加载实验室信息，用于展示名称与简介 */
const loadLab = async (): Promise<void> => {
  if (!labId) return
  try {
    lab.value = await getLabApi(labId)
  } catch (error) {
    showApiError(error)
  }
}

/** 加载该实验室下的设备分页数据，维修中的设备也会展示 */
const loadEquipment = async (): Promise<void> => {
  if (!labId) return
  loading.value = true
  try {
    const result = await getEquipmentPageListApi({
      page: params.page,
      page_size: params.page_size,
      lab_id: labId,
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

/** 标题栏预约按钮：只预约实验室，清掉之前选中的设备 */
const handleReserveLab = (): void => {
  currentEquipment.value = null
  reserveVisible.value = true
}

/** 设备行预约按钮：带上当前设备 */
const handleReserveEquipment = (row: EquipmentInfo): void => {
  currentEquipment.value = row
  reserveVisible.value = true
}

const goBack = (): void => {
  void router.push('/manager/lablist')
}

onMounted(() => {
  if (!labId) {
    ElMessage.error('缺少实验室查询条件 [lab_id]')
    return
  }
  void loadLab()
  void loadEquipment()
})
</script>

<style scoped>
.page-title {
  font-size: 16px;
  font-weight: bold;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.lab-info {
  color: #666;
  margin-bottom: 16px;
  background-color: #f4f5ff;
  padding: 10px;
  border-radius: 6px;
}

.lab-description {
  margin-bottom: 10px;
}

.divider {
  margin: 0 10px;
}

.equipment-img-cell {
  min-height: 50px;
  display: flex;
  align-items: center;
}

.equipment-img {
  display: block;
  width: 50px;
  height: 50px;
  border-radius: 6px;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
