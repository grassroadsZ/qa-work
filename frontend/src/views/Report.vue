<template>
  <div v-if="exec">
    <div class="toolbar">
      <h3 style="margin:0">{{ report.api_case_id }} {{ report.title }} · 执行 #{{ exec.id }}</h3>
      <UBadge :color="tagType(exec.status)">{{ label(exec.status) }}</UBadge>
      <span v-if="exec.failure_phase" class="err-text">失败阶段：{{ phaseLabel(exec.failure_phase) }}</span>
      <span class="spacer" />
      <UButton color="neutral" variant="outline" @click="$router.push('/api-cases')">返回接口用例</UButton>
      <a :href="exec.report_html_url" target="_blank"><UButton color="neutral" variant="outline">HTML 报告</UButton></a>
      <UButton color="primary" variant="solid" :loading="rerunning" @click="rerun">重新执行</UButton>
      <UButton v-if="exec.status !== 'passed'" color="neutral" variant="outline"
               :loading="analyzing" @click="analyze">AI 分析失败</UButton>
      <UButton color="neutral" variant="outline" @click="toChat">跳对话分析</UButton>
    </div>
    <UAlert v-if="report.message" :title="report.message" style="margin-bottom:24px" :color="exec.status === 'passed' ? 'success' : exec.status === 'skipped' ? 'info' : 'error'" variant="subtle" />
    <p class="muted">
      环境 {{ report.environment_name }} · {{ fmtTime(report.started_at) }} · 耗时 {{ report.duration_ms }}ms ·
      步骤通过 {{ report.summary?.passed_steps }}/{{ report.summary?.total_steps }} ·
      断言通过 {{ report.summary?.passed_assertions }}/{{ report.summary?.total_assertions }} ·
      敏感字段已脱敏
    </p>

    <UCard v-if="analysis" class="analysis-card">
      <template #header>
        <strong>AI 失败分析：{{ analysis.category_label }}</strong>
        <UBadge color="warning" size="sm" style="margin-left:8px">
          置信度 {{ analysis.confidence }} · {{ analysis.ai_mode }}</UBadge>
      </template>
      <p>{{ analysis.reason }}</p>
      <p v-if="analysis.evidence?.length">证据：</p>
      <ul><li v-for="e in analysis.evidence" :key="e">{{ e }}</li></ul>
      <p v-if="analysis.suggestions?.length">建议：</p>
      <ul><li v-for="s in analysis.suggestions" :key="s">{{ s }}</li></ul>
      <UButton color="warning" variant="solid" :loading="savingLesson" @click="saveLesson">
        确认分流并存入知识库（失败教训）</UButton>
      <DraftCard v-if="lessonDraftId" :draft-id="lessonDraftId" :refresh-key="0" />
    </UCard>

    <UAccordion v-model="openSteps" type="multiple" class="page-card px-4"
                :items="flatSteps.map((step, i) => ({ value: String(i), slot: 'step', step }))">
      <template #default="{ item }">
        <span class="flex flex-wrap items-center gap-2 text-left">
          <UBadge size="sm" :color="tagType(item.step.status)">{{ label(item.step.status) }}</UBadge>
          <span :style="{ color: ['failed', 'error'].includes(item.step.status) ? '#c0392b' : '' }">
            [{{ phaseLabel(item.step.phase) }}] {{ item.step._prefix }}{{ item.step.name }}
            <template v-if="item.step.include">（子用例 {{ item.step.child_case_id }}）</template>
            <template v-if="item.step.deferred_from">（defer 清理，来自 {{ item.step.deferred_from }}）</template></span>
          <span class="muted">{{ item.step.api }} · {{ item.step.duration_ms }}ms
            <template v-if="item.step.attempts > 1">· 轮询 {{ item.step.attempts }} 次</template>
            <template v-if="item.step.relogin">· 401 已重登</template>
            <template v-if="item.step.ignored">· 清理失败已忽略</template></span>
        </span>
      </template>
      <template #step="{ item: { step } }">
        <UAlert v-if="step.error" color="error" :title="step.error" class="mb-2" variant="subtle" />
        <UAlert v-if="failureHint(step)" color="warning" :title="failureHint(step)" class="mb-2" variant="subtle" />
        <p v-if="step.started_at" class="muted">开始 {{ fmtTime(step.started_at) }} · 耗时 {{ step.duration_ms }}ms</p>
        <template v-if="step.params_override && Object.keys(step.params_override).length">
          <h4>include 参数覆盖</h4><pre>{{ pretty(step.params_override) }}</pre>
        </template>
        <template v-if="step.request?.url || Object.keys(pick(step.request, ['headers', 'query', 'body', 'files'])).length">
          <h4>请求 {{ step.request?.method }} {{ step.request?.url }}
            <UBadge v-if="step.request?.body_type" size="sm" color="neutral" variant="subtle">{{ step.request.body_type }}</UBadge>
            <UButton v-if="step.request?.url" size="xs" color="neutral" variant="outline" @click="copyCurl(step)">复制 curl 复现</UButton></h4>
          <pre v-if="Object.keys(pick(step.request, ['headers', 'query', 'body', 'files'])).length">{{ pretty(pick(step.request, ['headers', 'query', 'body', 'files'])) }}</pre>
        </template>
        <template v-if="step.response?.status_code || Object.keys(pick(step.response, ['headers', 'body'])).length">
          <h4>响应 {{ step.response?.status_code }} · {{ step.duration_ms }}ms</h4>
          <pre v-if="Object.keys(pick(step.response, ['headers', 'body'])).length">{{ pretty(pick(step.response, ['headers', 'body'])) }}</pre>
        </template>
        <template v-if="step.extract && Object.keys(step.extract).length">
          <h4>提取变量</h4><pre>{{ pretty(step.extract) }}</pre>
        </template>
        <template v-if="step.assertions?.length">
          <h4>断言</h4>
          <div class="overflow-x-auto">
            <UTable empty="暂无数据" :columns="assertColumns" :data="step.assertions"
                    :meta="{ class: { tr: (row) => row.original.passed ? '' : 'assert-failed' } }" />
          </div>
        </template>
      </template>
    </UAccordion>
  </div>
  <UAlert v-else-if="error" color="error" :title="error" variant="subtle" />
  <p v-else class="muted">加载执行报告…</p>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { badge } from '../render'
import { message, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const route = useRoute(), router = useRouter()
const exec = ref(null), analysis = ref(null), analyzing = ref(false), error = ref('')
const savingLesson = ref(false), lessonDraftId = ref(null), rerunning = ref(false)
const openSteps = ref([])
const report = computed(() => exec.value?.report || {})
const flatSteps = computed(() => {
  const out = []
  const walk = (steps, prefix) => {
    for (const step of steps || []) {
      out.push({ ...step, _prefix: prefix })
      if (step.sub_steps?.length) walk(step.sub_steps, `${prefix}${step.name}（include ${step.include}）/ `)
    }
  }
  walk(report.value.steps, '')
  return out
})
const label = (s) => ({ passed: '通过', failed: '失败', error: '错误', skipped: '跳过', running: '运行中' }[s] || s)
const tagType = (s) => ({ passed: 'success', failed: 'error', error: 'error', skipped: 'neutral', running: 'warning' }[s] || 'neutral')
const phaseLabel = (p) => ({ login: '自动登录', setup: '前置准备', steps: '正式步骤', teardown: '清理' }[p] || p)
const fmt = (v) => v === undefined || v === null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v)
const pretty = (v) => v === undefined || v === null || v === '' ? '（空）'
  : typeof v === 'string' ? v : JSON.stringify(v, null, 2)
function pick(obj, keys) {
  const out = {}
  for (const k of keys) if (obj?.[k] !== undefined && JSON.stringify(obj[k]) !== '{}') out[k] = obj[k]
  return out
}
const assertColumns = [
  { id: 'description', header: '断言说明', cell: ({ row }) => row.original.description || '' },
  { accessorKey: 'type', header: '类型' },
  { id: 'path', header: '路径/列', cell: ({ row }) => row.original.path || row.original.column || '' },
  { accessorKey: 'op', header: 'op' },
  { id: 'expected', header: '期望', cell: ({ row }) => fmt(row.original.expected) },
  { id: 'actual', header: '实际', cell: ({ row }) => fmt(row.original.actual) },
  { id: 'passed', header: '结果', cell: ({ row }) =>
      badge(row.original.passed ? 'success' : 'error', row.original.passed ? '通过' : '失败') },
  { accessorKey: 'message', header: '说明' },
]
function failureHint(step) {
  if (!['failed', 'error'].includes(step.status)) return ''
  const code = step.response?.status_code
  if (code >= 500) return `服务端异常 HTTP ${code}，带下方请求/响应查被测服务日志`
  if (code === 401 || code === 403) return `鉴权失败 HTTP ${code}，查登录前置与 token 引用`
  if (code >= 400) return `请求被拒 HTTP ${code}，核对接口路径与参数`
  const bad = (step.assertions || []).filter(a => !a.passed)
  if (bad.length) return `断言未过 ${bad.length} 条：` + bad.map(a =>
    `${a.path || a.type} 期望 ${a.op} ${fmt(a.expected)}，实际 ${fmt(a.actual)}`).join('；')
  return ''
}
function curlOf(step) {
  const r = step.request || {}
  let url = r.url || ''
  const q = new URLSearchParams(r.query || {}).toString()
  if (q) url += (url.includes('?') ? '&' : '?') + q
  const lines = [`curl -X ${r.method || 'GET'} '${url}'`]
  for (const [k, v] of Object.entries(r.headers || {})) lines.push(`  -H '${k}: ${v}'`)
  if (r.body !== undefined && r.body !== null && JSON.stringify(r.body) !== '{}') {
    if (r.body_type === 'form' || r.body_type === 'multipart') {
      for (const [k, v] of Object.entries(r.body))
        for (const x of Array.isArray(v) ? v : [v])
          lines.push(r.body_type === 'form' ? `  --data-urlencode '${k}=${x}'` : `  -F '${k}=${x}'`)
    } else lines.push(`  -d '${JSON.stringify(r.body)}'`)
  }
  return lines.join(' \\\n')
}
async function copyCurl(step) {
  try { await navigator.clipboard.writeText(curlOf(step)); message.success('curl 已复制（敏感字段已脱敏，替换 *** 后执行）') }
  catch { message.error('复制失败，浏览器不允许剪贴板') }
}
const fmtTime = (v) => v ? String(v).replace('T', ' ').replace(/\.\d+/, '').replace(/\+\d{2}:\d{2}$/, '') : ''
async function rerun() {
  const pid = props.pid || exec.value.project_id
  if (!pid || !exec.value.environment_id) { message.warning('缺少项目或环境信息，回接口用例页执行'); return }
  rerunning.value = true
  try {
    const r = await api.execute(pid, {
      api_case_id: report.value.api_case_id, environment_id: exec.value.environment_id })
    message[r.status === 'passed' ? 'success' : 'warning'](
      `${report.value.api_case_id} 重新执行${label(r.status)}（#${r.id}）`)
    router.push(`/reports/${r.id}`)
  } catch (e) { message.error(errText(e)) }
  rerunning.value = false
}
async function analyze() {
  analyzing.value = true
  try { analysis.value = await api.analyzeExecution(exec.value.id) }
  catch (e) { message.error(errText(e)) }
  analyzing.value = false
}
async function saveLesson() {
  savingLesson.value = true
  try {
    const d = await api.failureLesson(exec.value.id, { confirm: true })
    lessonDraftId.value = d.id
    message.success('失败教训知识草案已生成，采纳后落入知识库')
  } catch (e) { message.error(errText(e)) }
  savingLesson.value = false
}
function toChat() {
  router.push({ path: '/chat', query: {
    prefill: `分析执行报告 #${exec.value.id}（${report.value.api_case_id}）的失败原因并分流`,
    autosend: 1 } })
}
onMounted(async () => {
  try {
    exec.value = await api.execution(route.params.id)
    analysis.value = exec.value.summary?.analysis || report.value.analysis || null
    openSteps.value = flatSteps.value
      .map((s, i) => ['failed', 'error'].includes(s.status) ? String(i) : null).filter(Boolean)
  } catch (e) { error.value = errText(e) }
})
</script>
<style scoped>
pre { background: #f5f5f7; padding: 10px 12px; border-radius: 10px; overflow: auto;
  white-space: pre-wrap; word-break: break-all; }
.analysis-card { margin-bottom: 14px; border: 1px solid #d9d9df; border-left: 2px solid #8f4c04;
  border-radius: 16px; }
.assert-failed td { background: #fdf0ee !important; color: #a02e22; }
</style>
