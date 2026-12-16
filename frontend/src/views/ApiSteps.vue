<template>
  <!-- 接口用例结构化步骤视图：setup/steps/teardown 分段，序号/接口/参数/断言/提取 -->
  <div class="api-steps">
    <div v-if="meta.length" class="flex flex-wrap gap-1.5 mb-3">
      <UBadge v-for="m in meta" :key="m" size="sm" color="neutral" variant="subtle">{{ m }}</UBadge>
    </div>
    <template v-for="phase in phases" :key="phase.key">
      <p v-if="phase.steps.length" class="phase-title">{{ phase.label }}</p>
      <div v-for="(s, i) in phase.steps" :key="phase.key + i" class="step-card">
        <div class="flex flex-wrap items-center gap-2">
          <span class="step-no">{{ i + 1 }}</span>
          <strong class="text-sm">{{ s.name || '未命名步骤' }}</strong>
          <UBadge v-if="s.include" size="sm" color="warning" variant="subtle">引用子用例 {{ s.include }}</UBadge>
          <code v-else-if="s.api" class="api-code">{{ s.api }}</code>
          <UBadge v-if="s.poll" size="sm" color="neutral" variant="subtle">
            轮询 {{ s.poll.interval }}s / 超时 {{ s.poll.timeout }}s</UBadge>
          <UBadge v-if="s.on_failure" size="sm" color="neutral" variant="subtle">
            失败{{ s.on_failure === 'ignore' ? '忽略' : s.on_failure }}</UBadge>
        </div>
        <table v-if="paramRows(s).length" class="param-table">
          <tbody>
            <tr v-for="r in paramRows(s)" :key="r.path">
              <td class="param-name">{{ r.path }}</td>
              <td class="param-val">{{ r.text }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="s.assert?.length" class="mt-2 flex flex-col gap-1">
          <p v-for="(a, j) in s.assert" :key="j" class="assert-line">
            <UBadge size="sm" color="success" variant="subtle">断言</UBadge>
            <span>{{ assertText(a) }}</span>
            <UBadge v-for="v in a.verifies || []" :key="v" size="sm" color="neutral" variant="subtle">{{ v }}</UBadge>
          </p>
        </div>
        <p v-if="s.extract && Object.keys(s.extract).length" class="extract-line">
          <UBadge size="sm" color="neutral" variant="subtle">提取</UBadge>
          <span v-for="(v, k) in s.extract" :key="k" class="extract-item">{{ k }} ← {{ v }}</span>
        </p>
      </div>
    </template>
    <p v-if="!phases.some(p => p.steps.length)" class="muted">暂无步骤</p>
  </div>
</template>

<script setup>
import { computed } from 'vue'
const props = defineProps({ payload: { type: Object, default: () => ({}) } })
const phases = computed(() => [
  { key: 'setup', label: '前置准备', steps: props.payload.setup || [] },
  { key: 'steps', label: '执行步骤', steps: props.payload.steps || [] },
  { key: 'teardown', label: '清理', steps: props.payload.teardown || [] },
])
const meta = computed(() => {
  const p = props.payload, out = []
  if (p.covers?.length) out.push('覆盖 ' + p.covers.map(c => c.point || c).join('、'))
  if (p.tags?.length) out.push('标签 ' + p.tags.join('、'))
  if (p.requires_trading_hours) out.push('需交易时段')
  return out
})
function specText(spec) {
  if (spec && typeof spec === 'object' && spec.source) {
    if (spec.source === 'constant') return JSON.stringify(spec.value)
    if (spec.source === 'ref') return '引用 ' + spec.ref
    if (spec.source === 'func') return '函数 ' + spec.func +
      (spec.args ? '(' + Object.entries(spec.args).map(([k, v]) => `${k}=${v}`).join(', ') + ')' : '')
    if (spec.source === 'file') return '文件 ' + (spec.path || spec.file || '')
    return spec.source + ' ' + JSON.stringify(spec.value ?? spec.ref ?? '')
  }
  return JSON.stringify(spec)
}
function paramRows(step) {
  const rows = []
  const walk = (obj, prefix) => {
    for (const [k, v] of Object.entries(obj || {})) {
      const path = prefix ? `${prefix}.${k}` : k
      if (v && typeof v === 'object' && !v.source && !Array.isArray(v)) walk(v, path)
      else rows.push({ path, text: specText(v) })
    }
  }
  walk(step.body, '')
  walk(step.query, 'query')
  walk(step.headers, 'header')
  if (step.params && step.include) walk(step.params, 'params')
  return rows
}
function assertText(a) {
  if (a.type === 'db') return `DB ${a.column || ''} ${a.op} ${JSON.stringify(a.value)}` +
    (a.base_ref ? `（相对 ${a.base_ref} 增量）` : '') + (a.sql ? ` · ${a.sql}` : '')
  const target = a.type === 'status_code' ? '状态码' : (a.path || a.type)
  return `${target} ${a.op || ''} ${a.value !== undefined ? JSON.stringify(a.value) : ''}`.trim()
}
</script>

<style scoped>
.phase-title { margin: 16px 0 8px; font-size: 13px; font-weight: 600; color: #515156; }
.step-card { border: 1px solid #d9d9df; border-radius: 12px; padding: 12px 16px; margin-bottom: 8px; background: #fff; }
.step-no { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%;
  background: #111111; color: #fff; font-size: 12px; font-weight: 600; }
.api-code { font-size: 12px; background: #f5f5f7; border-radius: 6px; padding: 2px 8px; word-break: break-all; }
.param-table { width: 100%; margin-top: 8px; border-collapse: collapse; font-size: 13px; }
.param-table td { padding: 4px 8px; border-top: 1px solid #f0f0f3; vertical-align: top; }
.param-name { width: 180px; color: #515156; font-family: ui-monospace, monospace; font-size: 12px; }
.param-val { word-break: break-all; }
.assert-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 0; font-size: 13px; }
.extract-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 8px 0 0; font-size: 13px; }
.extract-item { font-family: ui-monospace, monospace; font-size: 12px; }
</style>
