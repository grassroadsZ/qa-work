import { h } from 'vue'
import UBadge from '@nuxt/ui/components/Badge.vue'
import UButton from '@nuxt/ui/components/Button.vue'
import UCheckbox from '@nuxt/ui/components/Checkbox.vue'

// 表格 cell 渲染辅助（UTable TanStack 列）
export const badge = (color, label, extra = {}) =>
  h(UBadge, { color, variant: 'subtle', size: 'sm', ...extra }, { default: () => label })
export const btn = (label, { color = 'neutral', variant = 'outline', onClick, loading, disabled } = {}) =>
  h(UButton, { color, variant, size: 'xs', loading, disabled,
    onClick: (e) => { e.stopPropagation(); onClick?.(e) } }, { default: () => label })
export const space = (children) => h('div', { class: 'flex flex-wrap items-center gap-1.5' }, children)
export const checkCell = (row) => h(UCheckbox, {
  modelValue: row.getIsSelected(),
  indeterminate: row.getIsSomeSelected(),
  'onUpdate:modelValue': (v) => row.toggleSelected(!!v),
  onClick: (e) => e.stopPropagation(),
})
export const checkHeader = (table) => h(UCheckbox, {
  modelValue: table.getIsAllPageRowsSelected(),
  indeterminate: table.getIsSomePageRowsSelected(),
  'onUpdate:modelValue': (v) => table.toggleAllPageRowsSelected(!!v),
})
