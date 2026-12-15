<template>
  <div v-if="exec">
    <div class="toolbar">
      <h3 style="margin:0">{{ report.api_case_id }} {{ report.title }} · 执行 #{{ exec.id }}</h3>
      <n-tag :type="tagType(exec.status)" :bordered="false">{{ label(exec.status) }}</n-tag>
      <span v-if="exec.failure_phase" class="err-text">失败阶段：{{ phaseLabel(exec.failure_phase) }}</span>
      <span class="spacer" />
      <n-button @click="$router.push('/api-cases')">返回接口用例</n-button>
      <a :href="exec.report_html_url" target="_blank"><n-button>HTML 报告</n-button></a>
      <n-button type="primary" :loading="analyzing" @click="analyze">AI 分析失败</n-button>
      <n-button @click="toChat">跳对话分析</n-button>
    </div>
    <n-alert v-if="report.message" :title="report.message" style="margin-bottom:14px"
             :type="exec.status === 'passed' ? 'success' : exec.status === 'skipped' ? 'info' : 'error'" />
    <p class="muted">
      环境 {{ report.environment_name }} · {{ report.started_at }} · 耗时 {{ report.duration_ms }}ms ·
      步骤通过 {{ report.summary?.passed_steps }}/{{ report.summary?.total_steps }} ·
      断言通过 {{ report.summary?.passed_assertions }}/{{ report.summary?.total_assertions }} ·
      敏感字段已脱敏
    </p>

    <n-card v-if="analysis" size="small" class="analysis-card">
      <template #header>
        <strong>AI 失败分析：{{ analysis.category_label }}</strong>
        <n-tag size="small" type="warning" :bordered="false" style="margin-left:8px">
          置信度 {{ analysis.confidence }} · {{ analysis.ai_mode }}</n-tag>
      </template>
      <p>{{ analysis.reason }}</p>
      <p v-if="analysis.evidence?.length">证据：</p>
      <ul><li v-for="e in analysis.evidence" :key="e">{{ e }}</li></ul>
      <p v-if="analysis.suggestions?.length">建议：</p>
      <ul><li v-for="s in analysis.suggestions" :key="s">{{ s }}</li></ul>
      <n-button type="warning" :loading="savingLesson" @click="saveLesson">
        确认分流并存入知识库（失败教训）</n-button>
      <DraftCard v-if="lessonDraftId" :draft-id="lessonDraftId" :refresh-key="0" />
    </n-card>

    <n-collapse v-model:expanded-names="openSteps" class="page-card" style="padding:4px 18px">
      <n-collapse-item v-for="(step, i) in flatSteps" :key="i" :name="i">
        <template #header>
          <n-tag size="small" :type="tagType(step.status)" :bordered="false" style="margin-right:8px">
            {{ label(step.status) }}</n-tag>
          <span :style="{ color: ['failed', 'error'].includes(step.status) ? '#c0392b' : '' }">
            [{{ phaseLabel(step.phase) }}] {{ step._prefix }}{{ step.name }}
            <template v-if="step.include">（子用例 {{ step.child_case_id }}）</template>
            <template v-if="step.deferred_from">（defer 清理，来自 {{ step.deferred_from }}）</template></span>
          <span class="muted" style="margin-left:8px">{{ step.api }} · {{ step.duration_ms }}ms
            <template v-if="step.attempts > 1">· 轮询 {{ step.attempts }} 次</template>
            <template v-if="step.relogin">· 401 已重登</template>
            <template v-if="step.ignored">· 清理失败已忽略</template></span>
        </template>
        <n-alert v-if="step.error" type="error" :title="step.error" style="margin-bottom:8px" />
        <template v-if="step.params_override && Object.keys(step.params_override).length">
          <h4>include 参数覆盖</h4><pre>{{ pretty(step.params_override) }}</pre>
        </template>
        <h4>请求 {{ step.request?.method }} {{ step.request?.url }}</h4>
        <pre>{{ pretty(pick(step.request, ['headers', 'query', 'body', 'files'])) }}</pre>
        <h4>响应 {{ step.response?.status_code }}</h4>
        <pre>{{ pretty(step.response?.body) }}</pre>
        <template v-if="step.extract && Object.keys(step.extract).length">
          <h4>提取变量</h4><pre>{{ pretty(step.extract) }}</pre>
        </template>
        <template v-if="step.assertions?.length">
          <h4>断言</h4>
          <n-data-table size="small" :columns="assertColumns" :data="step.assertions"
                        :row-key="(r, idx) => idx" :bordered="false" :scroll-x="820"
                        :row-class-name="row => row.passed ? '' : 'assert-failed'" />
        </template>
      </n-collapse-item>
    </n-collapse>
  </div>
  <n-alert v-else-if="error" type="error" :title="error" />
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NTag, NButton, NAlert, NCard, NCollapse, NCollapseItem, NDataTable } from 'naive-ui'
import { message, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const route = useRoute(), router = useRouter()
const exec = ref(null), analysis = ref(null), analyzing = ref(false), error = ref('')
const savingLesson = ref(false), lessonDraftId = ref(null)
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
const tagType = (s) => ({ passed: 'success', failed: 'error', error: 'error', skipped: 'default', running: 'warning' }[s] || 'default')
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
  { title: '类型', key: 'type', width: 110 },
  { title: '路径/列', key: 'path', width: 200, render: (row) => row.path || row.column || '' },
  { title: 'op', key: 'op', width: 90 },
  { title: '期望', key: 'expected', render: (row) => fmt(row.expected) },
  { title: '实际', key: 'actual', render: (row) => fmt(row.actual) },
  { title: '结果', key: 'passed', width: 80, render: (row) =>
      h(NTag, { size: 'small', type: row.passed ? 'success' : 'error', bordered: false },
        { default: () => row.passed ? '通过' : '失败' }) },
  { title: '说明', key: 'message' },
]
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
      .map((s, i) => ['failed', 'error'].includes(s.status) ? i : -1).filter(i => i >= 0)
  } catch (e) { error.value = errText(e) }
})
</script>
<style scoped>
pre { background: #f2f6f4; padding: 10px 12px; border-radius: 10px; overflow: auto;
  white-space: pre-wrap; word-break: break-all; }
.analysis-card { margin-bottom: 14px; border: 1px solid #e3c58f; border-left: 4px solid #c47b12;
  border-radius: 14px; }
:deep(.assert-failed td) { background: #fdf0ee !important; color: #a02e22; }
</style>
