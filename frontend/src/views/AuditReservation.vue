<template>
  <div>
    <el-card>
      <template #header>
        <span class="page-title">预约审核</span>
      </template>

      <div class="search-bar">
        <el-select
          v-model="params.status"
          placeholder="请选择状态"
          class="status-select"
          clearable
          @change="handleSearch"
          @clear="handleSearch"
        >
          <el-option :value="0" label="待审核" />
          <el-option :value="1" label="已通过" />
          <el-option :value="2" label="已拒绝" />
          <el-option :value="3" label="已取消" />
        </el-select>
        <el-button type="primary" @click="handleSearch">查询</el-button>
      </div>

      <el-table
        v-loading="loading"
        :data="tableData"
        row-key="id"
        row-class-name="reservation-row"
        style="width: 100%"
        @row-click="openDetails"
      >
        <el-table-column prop="lab_name" label="实验室" min-width="140">
          <template #default="{ row }">{{ row.lab_name ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="预约类型" width="100">
          <template #default="{ row }">
            <el-tag :type="row.type === '实验室' ? 'success' : 'primary'">{{ row.type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="设备" min-width="140">
          <template #default="{ row }">{{ row.equipment_name || '-' }}</template>
        </el-table-column>
        <el-table-column prop="date" label="日期" width="120" />
        <el-table-column label="预约时段" width="130">
          <template #default="{ row }">{{ row.start_time }} - {{ row.end_time }}</template>
        </el-table-column>
        <el-table-column label="备注" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">{{ row.remark || '-' }}</template>
        </el-table-column>
        <el-table-column label="预约人" width="100">
          <template #default="{ row }">{{ row.user_name ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="预约状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="审核理由" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.audit_reason || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" text @click.stop="openDetails(row)">详情</el-button>
            <template v-if="row.status === 0">
              <el-button type="success" text bg @click.stop="openAudit(row, 1)">通过</el-button>
              <el-button type="danger" text bg @click.stop="openAudit(row, 2)">拒绝</el-button>
            </template>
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
          @current-change="load"
        />
      </div>
    </el-card>
    <ReservationDetailDialog
      v-model:visible="detailVisible"
      :reservation-id="selectedReservationId"
      :audit-status="selectedAuditStatus"
      @audited="handleAudited"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { getReservationPageListApi } from '@/api/reservation'
import { showApiError } from '@/api/request'
import type { ReservationInfo } from '@/api/types'
import ReservationDetailDialog from '@/components/ReservationDetailDialog.vue'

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

const loading = ref(false)
const tableData = ref<ReservationInfo[]>([])
const total = ref(0)
const detailVisible = ref(false)
const selectedReservationId = ref<number | null>(null)
const selectedAuditStatus = ref<1 | 2>()

const openDetails = (row: ReservationInfo): void => {
  selectedReservationId.value = row.id
  selectedAuditStatus.value = undefined
  detailVisible.value = true
}

const openAudit = (row: ReservationInfo, status: 1 | 2): void => {
  selectedReservationId.value = row.id
  selectedAuditStatus.value = status
  detailVisible.value = true
}

/** 查询条件，审核页默认筛「待审核」 */
const params = reactive<{
  page: number
  page_size: number
  status: number | null
}>({
  page: 1,
  page_size: 10,
  status: 0,
})

/** 加载当前页数据 */
const load = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getReservationPageListApi({
      page: params.page,
      page_size: params.page_size,
      // null 不传，表示按全部状态查询
      status: params.status ?? undefined,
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

const handleAudited = async (): Promise<void> => {
  if (params.status === 0 && tableData.value.length === 1 && params.page > 1) {
    params.page -= 1
  }
  await load()
}

onMounted(() => {
  void load()
})
</script>

<style scoped>
:deep(.reservation-row) {
  cursor: pointer;
}

.page-title {
  font-size: 16px;
  font-weight: bold;
}

.search-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.status-select {
  width: 200px;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
