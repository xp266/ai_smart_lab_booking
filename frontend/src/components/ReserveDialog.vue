<template>
  <el-dialog
    :model-value="visible"
    title="预约"
    width="450px"
    @open="handleOpen"
    @opened="handleOpened"
    @close="emit('update:visible', false)"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="80px" class="reserve-form">
      <el-form-item label="实验室">
        <el-input :model-value="labName ?? ''" disabled />
      </el-form-item>
      <el-form-item label="设备">
        <el-input :model-value="equipmentName || '不预约设备'" disabled />
      </el-form-item>
      <el-form-item label="预约日期" prop="date">
        <el-date-picker
          v-model="form.date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="请选择日期"
          class="full-width"
        />
      </el-form-item>
      <el-form-item label="开始时间" prop="startTime">
        <el-time-picker
          v-model="form.startTime"
          format="HH:mm"
          value-format="HH:mm"
          placeholder="请选择开始时间"
          class="full-width"
        />
      </el-form-item>
      <el-form-item label="结束时间" prop="endTime">
        <el-time-picker
          v-model="form.endTime"
          format="HH:mm"
          value-format="HH:mm"
          placeholder="请选择结束时间"
          class="full-width"
        />
      </el-form-item>
      <el-form-item label="备注" prop="remark">
        <el-input
          v-model="form.remark"
          type="textarea"
          maxlength="2000"
          :autosize="{ minRows: 4, maxRows: 10 }"
          show-word-limit
          placeholder="请填写预约理由/用途（必填）"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="emit('update:visible', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { nextTick, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'

import { createReservationApi } from '@/api/reservation'
import { showApiError } from '@/api/request'

/** 预约弹窗，实验室列表和设备列表共用；不传 equipmentId 表示只预约实验室 */
const props = defineProps<{
  visible: boolean
  labId?: number
  labName?: string
  equipmentId?: number
  equipmentName?: string
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
}>()

interface ReserveForm {
  date: string
  startTime: string
  endTime: string
  remark: string
}

const submitting = ref(false)
const formRef = ref<FormInstance>()

const defaultForm = (): ReserveForm => ({
  date: '',
  startTime: '09:00',
  endTime: '18:00',
  remark: '',
})

const form = reactive<ReserveForm>(defaultForm())

const rules: FormRules<ReserveForm> = {
  date: [{ required: true, message: '请选择预约日期', trigger: 'change' }],
  startTime: [{ required: true, message: '请选择开始时间', trigger: 'change' }],
  endTime: [{ required: true, message: '请选择结束时间', trigger: 'change' }],
  remark: [
    {
      required: true,
      whitespace: true,
      message: '请填写预约理由/用途',
      trigger: 'blur',
    },
    { max: 2000, message: '备注不能超过 2000 个字符', trigger: 'blur' },
  ],
}

/** 每次打开时重置表单，避免残留上一次填写的内容 */
const handleOpen = (): void => {
  Object.assign(form, defaultForm())
}

/** 弹窗完全打开后清掉上一次留下的校验提示 */
const handleOpened = (): void => {
  void nextTick(() => formRef.value?.clearValidate())
}

const handleSubmit = async (): Promise<void> => {
  if (!formRef.value || submitting.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  if (props.labId === undefined) {
    ElMessage.error('缺少实验室信息')
    return
  }

  submitting.value = true
  try {
    await createReservationApi({
      lab_id: props.labId,
      equipment_id: props.equipmentId,
      date: form.date,
      start_time: form.startTime,
      end_time: form.endTime,
      remark: form.remark.trim(),
    })
    ElMessage.success('预约已提交，请等待审核')
    emit('update:visible', false)
  } catch (error) {
    showApiError(error)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.reserve-form {
  width: 100%;
  padding-right: 30px;
  padding-top: 16px;
}

.full-width {
  width: 100%;
}
</style>
