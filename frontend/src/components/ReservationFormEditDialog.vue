<template>
  <el-dialog
    :model-value="visible"
    title="编辑预约信息"
    width="480px"
    :close-on-click-modal="false"
    @open="handleOpen"
    @opened="handleOpened"
    @close="emit('update:visible', false)"
  >
    <el-form ref="formRef" :model="editForm" :rules="rules" label-width="80px" class="edit-form">
      <el-form-item label="实验室" prop="lab_id">
        <el-select
          v-model="editForm.lab_id"
          placeholder="请选择实验室"
          class="full-width"
          :loading="labLoading"
          @change="handleLabChange"
        >
          <el-option
            v-for="item in labs"
            :key="item.id"
            :label="labLabel(item)"
            :value="item.id"
            :disabled="item.status !== 1"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="设备">
        <el-select
          v-model="editForm.equipment_id"
          placeholder="不预约设备（仅预约实验室）"
          class="full-width"
          :loading="equipmentLoading"
          :disabled="editForm.lab_id === null"
        >
          <el-option :value="0" label="不预约设备（仅预约实验室）" />
          <el-option
            v-for="item in equipments"
            :key="item.id"
            :label="equipmentLabel(item)"
            :value="item.id"
            :disabled="item.status !== 1"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="预约日期" prop="date">
        <el-date-picker
          v-model="editForm.date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="请选择日期"
          class="full-width"
        />
      </el-form-item>
      <el-form-item label="开始时间" prop="start_time">
        <el-time-picker
          v-model="editForm.start_time"
          format="HH:mm"
          value-format="HH:mm"
          placeholder="请选择开始时间"
          class="full-width"
          @change="handleStartTimeChange"
        />
      </el-form-item>
      <el-form-item label="结束时间" prop="end_time">
        <el-time-picker
          v-model="editForm.end_time"
          format="HH:mm"
          value-format="HH:mm"
          placeholder="请选择结束时间"
          class="full-width"
        />
      </el-form-item>
      <el-form-item label="备注" prop="remark">
        <el-input
          v-model="editForm.remark"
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
      <el-button type="primary" @click="handleSubmit">生成新卡片</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { nextTick, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'

import { getEquipmentPageListApi } from '@/api/equipment'
import { getLabPageListApi } from '@/api/lab'
import { showApiError } from '@/api/request'
import type {
  EquipmentInfo,
  LabInfo,
  ReservationFormEditPayload,
  ReservationFormInfo,
} from '@/api/types'

interface EditFormModel {
  lab_id: number | null
  /** 0 表示不预约设备，其余为设备 ID */
  equipment_id: number
  date: string
  start_time: string
  end_time: string
  remark: string
}

const props = defineProps<{
  visible: boolean
  form: ReservationFormInfo | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  confirm: [payload: ReservationFormEditPayload]
}>()

const formRef = ref<FormInstance>()
const labLoading = ref(false)
const equipmentLoading = ref(false)
const labs = ref<LabInfo[]>([])
const equipments = ref<EquipmentInfo[]>([])
/** 设备请求序号，快速切换实验室时丢弃过期的旧响应 */
let equipmentRequestId = 0

const defaultForm = (): EditFormModel => ({
  lab_id: null,
  equipment_id: 0,
  date: '',
  start_time: '09:00',
  end_time: '18:00',
  remark: '',
})

const editForm = reactive<EditFormModel>(defaultForm())

const validateEndTime = (
  _rule: unknown,
  value: string,
  callback: (error?: Error) => void,
): void => {
  if (value && editForm.start_time && value < editForm.start_time) {
    callback(new Error('结束时间不能早于开始时间'))
    return
  }
  callback()
}

const rules: FormRules<EditFormModel> = {
  lab_id: [{ required: true, message: '请选择实验室', trigger: 'change' }],
  date: [{ required: true, message: '请选择预约日期', trigger: 'change' }],
  start_time: [{ required: true, message: '请选择开始时间', trigger: 'change' }],
  end_time: [
    { required: true, message: '请选择结束时间', trigger: 'change' },
    { validator: validateEndTime, trigger: 'change' },
  ],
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

const labLabel = (item: LabInfo): string =>
  item.status === 1 ? item.name : `${item.name}（已关闭）`

const equipmentLabel = (item: EquipmentInfo): string =>
  item.status === 1 ? item.name : `${item.name}（维修中）`

const loadLabs = async (): Promise<void> => {
  labLoading.value = true
  try {
    const result = await getLabPageListApi({ page: 1, page_size: 100 })
    labs.value = result.list
  } catch (error) {
    labs.value = []
    showApiError(error)
  } finally {
    labLoading.value = false
  }
}

const loadEquipments = async (labId: number | null): Promise<void> => {
  const requestId = ++equipmentRequestId
  if (labId === null) {
    equipments.value = []
    equipmentLoading.value = false
    return
  }
  equipmentLoading.value = true
  try {
    const result = await getEquipmentPageListApi({ page: 1, page_size: 100, lab_id: labId })
    if (requestId === equipmentRequestId) {
      equipments.value = result.list
    }
  } catch (error) {
    if (requestId === equipmentRequestId) {
      equipments.value = []
      showApiError(error)
    }
  } finally {
    if (requestId === equipmentRequestId) {
      equipmentLoading.value = false
    }
  }
}

/** 每次打开时用当前卡片数据回填，并加载最新实验室与设备列表 */
const handleOpen = (): void => {
  const source = props.form
  if (!source) return
  Object.assign(editForm, {
    lab_id: source.lab_id,
    equipment_id: source.equipment_id ?? 0,
    date: source.date,
    start_time: source.start_time,
    end_time: source.end_time,
    remark: source.remark ?? '',
  })
  void loadLabs()
  void loadEquipments(source.lab_id)
}

/** 弹窗完全打开后清掉上一次留下的校验提示 */
const handleOpened = (): void => {
  void nextTick(() => formRef.value?.clearValidate())
}

const handleLabChange = (): void => {
  editForm.equipment_id = 0
  void loadEquipments(editForm.lab_id)
  void formRef.value?.validateField('lab_id').catch(() => undefined)
}

const handleStartTimeChange = (): void => {
  if (editForm.end_time) {
    void formRef.value?.validateField('end_time').catch(() => undefined)
  }
}

const handleSubmit = async (): Promise<void> => {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  if (editForm.lab_id === null) {
    ElMessage.error('请选择实验室')
    return
  }
  const lab = labs.value.find((item) => item.id === editForm.lab_id)
  if (!lab) {
    ElMessage.error('请选择实验室')
    return
  }
  if (lab.status !== 1) {
    ElMessage.error('该实验室已关闭，请重新选择')
    return
  }

  let equipment: EquipmentInfo | null = null
  if (editForm.equipment_id !== 0) {
    equipment = equipments.value.find((item) => item.id === editForm.equipment_id) ?? null
    if (!equipment) {
      ElMessage.error('请选择设备')
      return
    }
    if (equipment.status !== 1) {
      ElMessage.error('该设备正在维修，请重新选择')
      return
    }
  }

  emit('confirm', {
    lab_id: lab.id,
    lab_name: lab.name,
    equipment_id: equipment?.id ?? null,
    equipment_name: equipment?.name ?? null,
    date: editForm.date,
    start_time: editForm.start_time,
    end_time: editForm.end_time,
    remark: editForm.remark.trim(),
  })
  emit('update:visible', false)
}
</script>

<style scoped>
.edit-form {
  width: 100%;
  padding-right: 30px;
  padding-top: 16px;
}

.full-width {
  width: 100%;
}
</style>
