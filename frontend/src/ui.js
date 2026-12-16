import { reactive } from 'vue'
import { useToast } from '@nuxt/ui/composables'

// 全局 toast：UApp 顶部居中（App.vue toaster position），成功 4 秒 / 错误警告 6 秒，带关闭按钮
const DURATIONS = { success: 4000, info: 4000, warning: 6000, error: 6000 }
function toast(title, color, icon) {
  useToast().add({ title, color, icon, duration: DURATIONS[color], close: true })
}
export const message = {
  success: (t) => toast(t, 'success', 'i-lucide-circle-check'),
  error: (t) => toast(t, 'error', 'i-lucide-circle-alert'),
  warning: (t) => toast(t, 'warning', 'i-lucide-triangle-alert'),
  info: (t) => toast(t, 'info', 'i-lucide-info'),
}

// 全局确认框：App.vue 里 UModal 渲染 confirmState，确认 resolve、取消 reject('cancel')
export const confirmState = reactive({ open: false, title: '', content: '', resolve: null, reject: null })
export function confirm(content, title = '确认') {
  return new Promise((resolve, reject) => {
    Object.assign(confirmState, { open: true, title, content, resolve, reject })
  })
}
export function settleConfirm(ok) {
  confirmState.open = false
  if (ok) confirmState.resolve?.()
  else confirmState.reject?.('cancel')
  confirmState.resolve = confirmState.reject = null
}
export const errText = (e) => {
  const d = e.response?.data?.detail
  if (typeof d === 'string') return d
  if (d?.message) return d.message
  return e.response?.data?.message || e.message
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', '')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    return ok
  }
}
