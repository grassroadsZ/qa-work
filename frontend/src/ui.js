import { createDiscreteApi } from 'naive-ui'
import { themeOverrides } from './theme'

// 离散 API：各页面直接 import message/dialog，不必层层透传 provider
const { message, dialog } = createDiscreteApi(['message', 'dialog'], {
  configProviderProps: { themeOverrides },
})
export { message, dialog }

// 确认框：确认 resolve、取消 reject('cancel')，取消时 reject
export function confirm(content, title = '确认') {
  return new Promise((resolve, reject) => {
    dialog.warning({
      title, content,
      positiveText: '确定', negativeText: '取消',
      onPositiveClick: () => resolve(),
      onNegativeClick: () => reject('cancel'),
      onClose: () => reject('cancel'),
      onMaskClick: () => reject('cancel'),
    })
  })
}
export const errText = (e) => e.response?.data?.detail || e.response?.data?.message || e.message
