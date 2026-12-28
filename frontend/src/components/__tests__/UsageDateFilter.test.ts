import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import { ElDatePicker, ElOption, ElSelect } from 'element-plus'
import UsageDateFilter from '../UsageDateFilter.vue'

const mountFilter = () =>
  mount(
    defineComponent({
      components: { UsageDateFilter },
      setup: () => ({ range: ref<[string | null, string | null] | null>(null) }),
      template: '<UsageDateFilter v-model="range" />',
    }),
    {
      attachTo: document.body,
      global: { components: { ElDatePicker, ElSelect, ElOption } },
    },
  )

describe('UsageDateFilter', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 11, 28, 12))
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('keeps the end-date selection in the right input and preserves it when setting the start', async () => {
    const wrapper = mountFilter()
    const pickers = wrapper.findAllComponents(ElDatePicker)
    expect(pickers).toHaveLength(2)
    expect(pickers.map((picker) => picker.props('type'))).toEqual(['date', 'date'])
    pickers[1]!.vm.$emit('update:modelValue', '2026-12-25')
    await wrapper.vm.$nextTick()
    expect(wrapper.vm.range).toEqual([null, '2026-12-25'])
    expect(pickers[0]!.props('modelValue')).toBeNull()
    expect(pickers[1]!.props('modelValue')).toBe('2026-12-25')
    pickers[0]!.vm.$emit('update:modelValue', '2026-12-20')
    await wrapper.vm.$nextTick()
    expect(wrapper.vm.range).toEqual(['2026-12-20', '2026-12-25'])
    wrapper.unmount()
  })

  it('disallows future dates and an end before the start', async () => {
    const wrapper = mountFilter()
    const [start, end] = wrapper.findAllComponents(ElDatePicker)
    start!.vm.$emit('update:modelValue', '2026-12-20')
    await wrapper.vm.$nextTick()
    const disabled = end!.props('disabledDate')!
    expect(disabled(new Date(2026, 11, 19))).toBe(true)
    expect(disabled(new Date(2026, 11, 20))).toBe(false)
    expect(disabled(new Date(2026, 11, 28))).toBe(false)
    expect(disabled(new Date(2026, 11, 29))).toBe(true)
    end!.vm.$emit('update:modelValue', '2026-12-25')
    await wrapper.vm.$nextTick()
    expect(start!.props('disabledDate')!(new Date(2026, 11, 26))).toBe(true)
    wrapper.unmount()
  })

  it('clears one side without changing the other', async () => {
    const wrapper = mountFilter()
    wrapper.vm.range = ['2026-12-20', '2026-12-25']
    await wrapper.vm.$nextTick()
    wrapper.findAllComponents(ElDatePicker)[1]!.vm.$emit('update:modelValue', null)
    await wrapper.vm.$nextTick()
    expect(wrapper.vm.range).toEqual(['2026-12-20', null])
    wrapper.unmount()
  })

  it('opens one calendar for the end input and selects into that input', async () => {
    const wrapper = mountFilter()
    const endInput = wrapper.findAllComponents(ElDatePicker)[1]!.find('input')
    wrapper.findAllComponents(ElDatePicker)[1]!.vm.handleOpen()
    await flushPromises()
    const visibleTables = () =>
      Array.from(document.querySelectorAll('.el-date-table')).filter(
        (table) => !table.closest('[aria-hidden="true"], [style*="display: none"]'),
      )
    await vi.waitFor(() => {
      expect(visibleTables()).toHaveLength(1)
    })
    const panels = visibleTables()
    expect(panels).toHaveLength(1)
    expect(document.querySelector('.el-date-range-picker')).toBeNull()
    const day = Array.from(panels[0]!.querySelectorAll('td.available')).find(
      (cell) => cell.textContent?.trim() === '20',
    ) as HTMLElement
    expect(day).toBeDefined()
    day.click()
    await flushPromises()
    expect(wrapper.vm.range).toEqual([null, '2026-12-20'])
    expect((endInput.element as HTMLInputElement).value).toBe('2026-12-20')
    expect(wrapper.findComponent(UsageDateFilter).emitted('change')).toHaveLength(1)
    wrapper.unmount()
  })

  it('resets both dates and the selected shortcut when the parent resets', async () => {
    const wrapper = mountFilter()
    const select = wrapper.findComponent(ElSelect)
    select.vm.$emit('update:modelValue', 'week')
    select.vm.$emit('change', 'week')
    await wrapper.vm.$nextTick()
    wrapper.vm.range = null
    await wrapper.vm.$nextTick()
    expect(select.props('modelValue')).toBeNull()
    expect(wrapper.findAllComponents(ElDatePicker).map((item) => item.props('modelValue'))).toEqual(
      [null, null],
    )
    wrapper.unmount()
  })

  it.each([
    ['today', '2026-12-28', '2026-12-28'],
    ['week', '2026-12-22', '2026-12-28'],
    ['month', '2026-11-29', '2026-12-28'],
    ['thisMonth', '2026-12-01', '2026-12-28'],
    ['lastMonth', '2026-11-01', '2026-11-30'],
  ])('applies %s to both dates', async (preset, start, end) => {
    const wrapper = mountFilter()
    wrapper.findComponent(ElSelect).vm.$emit('change', preset)
    await wrapper.vm.$nextTick()
    expect(wrapper.vm.range).toEqual([start, end])
    expect(wrapper.findComponent(UsageDateFilter).emitted('change')).toHaveLength(1)
    wrapper.unmount()
  })
})
