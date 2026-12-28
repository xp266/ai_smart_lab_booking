<template>
  <div class="reservation-card" :class="`reservation-card-status-${form.status}`">
    <div class="card-header">
      <div class="card-title">
        <el-icon><Calendar /></el-icon>
        <span>预约确认卡片</span>
      </div>
      <el-tag :type="statusType" size="small" effect="light">{{ statusLabel }}</el-tag>
    </div>

    <div class="card-grid">
      <div class="card-field">
        <span class="field-label">实验室</span>
        <span class="field-value">{{ form.lab_name }}</span>
      </div>
      <div class="card-field">
        <span class="field-label">设备</span>
        <span class="field-value">{{ form.equipment_name || '不预约设备' }}</span>
      </div>
      <div class="card-field">
        <span class="field-label">预约日期</span>
        <span class="field-value">{{ form.date }}</span>
      </div>
      <div class="card-field">
        <span class="field-label">预约时段</span>
        <span class="field-value">{{ form.start_time }} - {{ form.end_time }}</span>
      </div>
      <div class="card-field card-field-full">
        <span class="field-label">备注</span>
        <span class="field-value">{{ form.remark || '无' }}</span>
      </div>
      <div v-if="form.status === 1 && form.reservation_id" class="card-field card-field-full">
        <span class="field-label">预约编号</span>
        <span class="field-value">#{{ form.reservation_id }}</span>
      </div>
    </div>

    <div v-if="form.status === 0" class="card-footer">
      <span class="card-hint">可编辑后让 AI 重新生成，确认后提交预约</span>
      <div class="card-actions">
        <el-button :disabled="disabled || submitting" @click="emit('edit')">编辑</el-button>
        <el-button
          type="primary"
          :loading="submitting"
          :disabled="disabled || submitting"
          @click="emit('confirm')"
        >
          确认提交
        </el-button>
      </div>
    </div>
    <div v-else class="card-tip">
      <template v-if="form.status === 1">
        预约已提交，可查看最新审核结果。
        <el-button v-if="form.reservation_id" link type="primary" @click="detailVisible = true"
          >查看预约详情</el-button
        >
      </template>
      <template v-else>该卡片已失效，请使用最新生成的卡片提交预约。</template>
    </div>
    <ReservationDetailDialog
      v-model:visible="detailVisible"
      :reservation-id="form.reservation_id"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { Calendar } from '@element-plus/icons-vue'

import type { ReservationFormInfo } from '@/api/types'
import ReservationDetailDialog from '@/components/ReservationDetailDialog.vue'

type TagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

const props = defineProps<{
  form: ReservationFormInfo
  submitting?: boolean
  disabled?: boolean
}>()
const detailVisible = ref(false)

const emit = defineEmits<{
  confirm: []
  edit: []
}>()

const STATUS_TYPE: Record<number, TagType> = {
  0: 'warning',
  1: 'success',
  2: 'info',
}

const STATUS_TEXT: Record<number, string> = {
  0: '待确认',
  1: '已提交',
  2: '已失效',
}

const statusType = computed<TagType>(() => STATUS_TYPE[props.form.status] ?? 'info')
const statusLabel = computed(() => STATUS_TEXT[props.form.status] ?? '未知状态')
</script>

<style scoped>
.reservation-card {
  width: 440px;
  max-width: 100%;
  overflow: hidden;
  background-color: #ffffff;
  border: 1px solid #d9ecff;
  border-radius: 10px;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.08);
}

.reservation-card-status-1 {
  border-color: #c2e7b0;
  box-shadow: 0 2px 8px rgba(103, 194, 58, 0.08);
}

.reservation-card-status-2 {
  background-color: #fafafa;
  border-color: #e4e7ed;
  box-shadow: none;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: linear-gradient(90deg, #ecf5ff, #f7fbff);
  border-bottom: 1px solid #e4effc;
}

.reservation-card-status-1 .card-header {
  background: linear-gradient(90deg, #f0f9eb, #f8fdf5);
  border-bottom-color: #e1f3d8;
}

.reservation-card-status-2 .card-header {
  background-color: #f5f7fa;
  background-image: none;
  border-bottom-color: #ebeef5;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.card-title .el-icon {
  color: #409eff;
}

.reservation-card-status-1 .card-title .el-icon {
  color: #67c23a;
}

.reservation-card-status-2 .card-title {
  color: #909399;
}

.reservation-card-status-2 .card-title .el-icon {
  color: #909399;
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 16px;
  padding: 12px 14px;
}

.card-field {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.card-field-full {
  grid-column: 1 / -1;
}

.field-label {
  font-size: 12px;
  color: #909399;
}

.field-value {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-size: 13px;
  color: #303133;
  word-break: break-word;
}

.reservation-card-status-2 .field-value {
  color: #909399;
}

.card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px;
  border-top: 1px solid #f0f2f5;
}

.card-hint {
  font-size: 12px;
  color: #909399;
}

.card-actions {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
}

.card-tip {
  padding: 9px 14px;
  border-top: 1px solid #f0f2f5;
  font-size: 12px;
  color: #909399;
}

.reservation-card-status-1 .card-tip {
  color: #67c23a;
}
</style>
