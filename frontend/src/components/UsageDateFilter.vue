<template>
  <div class="usage-date-filter">
    <el-date-picker
      v-model="startDate"
      type="date"
      value-format="YYYY-MM-DD"
      placeholder="开始日期"
      aria-label="开始日期"
      :disabled-date="disableStartDate"
      clearable
      @change="emit('change')"
    />
    <span class="separator">至</span>
    <el-date-picker
      v-model="endDate"
      type="date"
      value-format="YYYY-MM-DD"
      placeholder="结束日期"
      aria-label="结束日期"
      :disabled-date="disableEndDate"
      clearable
      @change="emit('change')"
    />
    <el-select
      v-model="preset"
      placeholder="快捷日期"
      aria-label="快捷日期"
      clearable
      @change="applyPreset"
    >
      <el-option v-for="item in presets" :key="item.value" v-bind="item" />
    </el-select>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const range = defineModel<[string | null, string | null] | null>({ required: true })
const emit = defineEmits<{ change: [] }>()
const preset = ref<string | null>(null)
const presets = [
  { label: '今天', value: 'today' },
  { label: '近 7 天', value: 'week' },
  { label: '近 30 天', value: 'month' },
  { label: '本月', value: 'thisMonth' },
  { label: '上月', value: 'lastMonth' },
]

const startDate = computed({
  get: () => range.value?.[0] ?? null,
  set: (value: string | null) => {
    preset.value = null
    range.value = [value || null, range.value?.[1] ?? null]
  },
})
const endDate = computed({
  get: () => range.value?.[1] ?? null,
  set: (value: string | null) => {
    preset.value = null
    range.value = [range.value?.[0] ?? null, value || null]
  },
})

const today = (): Date => {
  const date = new Date()
  date.setHours(0, 0, 0, 0)
  return date
}
const dateKey = (date: Date): string =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
const disableStartDate = (date: Date): boolean =>
  date > today() || (!!endDate.value && dateKey(date) > endDate.value)
const disableEndDate = (date: Date): boolean =>
  date > today() || (!!startDate.value && dateKey(date) < startDate.value)

const applyPreset = (value: string | null): void => {
  if (!value) {
    range.value = null
  } else {
    const start = today()
    const end = today()
    if (value === 'week') start.setDate(start.getDate() - 6)
    if (value === 'month') start.setDate(start.getDate() - 29)
    if (value === 'thisMonth') start.setDate(1)
    if (value === 'lastMonth') {
      start.setDate(1)
      start.setMonth(start.getMonth() - 1)
      end.setDate(0)
    }
    range.value = [dateKey(start), dateKey(end)]
  }
  emit('change')
}
watch(range, (value) => {
  if (!value) preset.value = null
})
</script>

<style scoped>
.usage-date-filter {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.usage-date-filter :deep(.el-date-editor.el-input) {
  width: 155px;
}
.usage-date-filter .el-select {
  width: 120px;
}
.separator {
  color: var(--el-text-color-secondary);
}
</style>
