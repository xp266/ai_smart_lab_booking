<template>
  <el-dialog
    :model-value="visible"
    :title="auditStatus ? `${auditStatus === 1 ? '通过' : '拒绝'}预约` : '预约详情'"
    width="min(640px, 94vw)"
    append-to-body
    :close-on-click-modal="!submitting"
    :close-on-press-escape="!submitting"
    :show-close="!submitting"
    @update:model-value="emit('update:visible', $event)"
  >
    <div v-loading="loading" class="detail-content">
      <template v-if="reservation">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="预约编号">#{{ reservation.id }}</el-descriptions-item>
          <el-descriptions-item label="预约人">{{
            reservation.user_name || '-'
          }}</el-descriptions-item>
          <el-descriptions-item label="实验室">{{
            reservation.lab_name || '-'
          }}</el-descriptions-item>
          <el-descriptions-item label="预约类型">{{ reservation.type }}</el-descriptions-item>
          <el-descriptions-item label="设备">{{
            reservation.equipment_name || '不预约设备'
          }}</el-descriptions-item>
          <el-descriptions-item label="预约日期">{{ reservation.date }}</el-descriptions-item>
          <el-descriptions-item label="预约时段"
            >{{ reservation.start_time }} - {{ reservation.end_time }}</el-descriptions-item
          >
          <el-descriptions-item label="预约状态">
            <el-tag :type="statusType">{{ statusText }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="提交时间">{{
            formatTimestamp(reservation.create_time)
          }}</el-descriptions-item>
          <el-descriptions-item label="预约备注">
            <div class="full-text">{{ reservation.remark || '未填写备注' }}</div>
          </el-descriptions-item>
          <template v-if="reservation.status === 1 || reservation.status === 2">
            <el-descriptions-item label="审核时间">{{
              formatTimestamp(reservation.audited_at)
            }}</el-descriptions-item>
            <el-descriptions-item :label="reservation.status === 2 ? '拒绝理由' : '通过理由'">
              <div class="full-text" :class="{ 'rejected-reason': reservation.status === 2 }">
                {{ reservation.audit_reason || '管理员未填写理由' }}
              </div>
            </el-descriptions-item>
          </template>
        </el-descriptions>
        <el-form
          v-if="auditStatus && reservation.status === 0"
          class="audit-form"
          label-position="top"
        >
          <el-form-item :label="`${auditStatus === 1 ? '通过' : '拒绝'}理由（选填，预约人可见）`">
            <el-input
              v-model="auditReason"
              type="textarea"
              :autosize="{ minRows: 4, maxRows: 10 }"
              maxlength="2000"
              show-word-limit
              :disabled="submitting"
              placeholder="可填写审核说明，帮助预约人了解审核结果"
            />
          </el-form-item>
        </el-form>
      </template>
      <el-empty v-else-if="!loading" description="未能加载预约详情" :image-size="72" />
    </div>
    <template #footer>
      <el-button :disabled="submitting" @click="emit('update:visible', false)">{{
        auditStatus ? '取消' : '关闭'
      }}</el-button>
      <el-button
        v-if="auditStatus && reservation?.status === 0"
        :type="auditStatus === 1 ? 'success' : 'danger'"
        :loading="submitting"
        :disabled="loading"
        @click="submitAudit"
        >确认{{ auditStatus === 1 ? '通过' : '拒绝' }}</el-button
      >
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { auditReservationApi, getReservationDetailApi } from '@/api/reservation'
import { showApiError } from '@/api/request'
import type { ReservationInfo } from '@/api/types'

const props = defineProps<{
  visible: boolean
  reservationId: number | null
  auditStatus?: 1 | 2
}>()
const emit = defineEmits<{
  'update:visible': [value: boolean]
  audited: []
}>()

const reservation = ref<ReservationInfo | null>(null)
const loading = ref(false)
const submitting = ref(false)
const auditReason = ref('')
let requestId = 0

const statusText = computed(
  () => ['待审核', '已通过', '已拒绝', '已取消'][reservation.value?.status ?? -1] || '-',
)
const statusType = computed(() => {
  const types = ['warning', 'success', 'danger', 'info'] as const
  return types[reservation.value?.status ?? -1] ?? 'info'
})
const formatTimestamp = (value: string | null): string =>
  value
    ? new Date(/(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`).toLocaleString('zh-CN', {
        hour12: false,
      })
    : '-'

watch(
  () => [props.visible, props.reservationId] as const,
  async ([visible, id]) => {
    const currentRequest = ++requestId
    if (!visible || id === null) return
    reservation.value = null
    auditReason.value = ''
    loading.value = true
    try {
      const result = await getReservationDetailApi(id)
      if (currentRequest === requestId) reservation.value = result
    } catch (error) {
      if (currentRequest === requestId) showApiError(error)
    } finally {
      if (currentRequest === requestId) loading.value = false
    }
  },
  { immediate: true },
)

const submitAudit = async (): Promise<void> => {
  if (!reservation.value || !props.auditStatus || submitting.value) return
  submitting.value = true
  try {
    await auditReservationApi(reservation.value.id, props.auditStatus, auditReason.value.trim())
    ElMessage.success(props.auditStatus === 1 ? '预约已通过' : '预约已拒绝')
    emit('audited')
    emit('update:visible', false)
  } catch (error) {
    showApiError(error)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.detail-content {
  min-height: 140px;
}

.full-text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 300px;
  overflow-y: auto;
  line-height: 1.7;
}

.rejected-reason {
  color: var(--el-color-danger);
}

.audit-form {
  margin-top: 20px;
}
</style>
