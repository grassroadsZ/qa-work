<template>
  <div v-if="exec">
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px">
      <h3 style="margin:0">{{ report.api_case_id }} {{ report.title }} · 执行 #{{ exec.id }}</h3>
      <el-tag :type="tagType(exec.status)">{{ label(exec.status) }}</el-tag>
      <span v-if="exec.failure_phase" style="color:#f56c6c">失败阶段：{{ phaseLabel(exec.failure_phase) }}</span>
      <span style="flex:1" />
      <el-button @click="$router.push('/api-cases')">返回接口用例</el-button>
      <a :href="exec.report_html_url" target="_blank"><el-button>HTML 报告</el-button></a>
      <el-button type="primary" :loading="analyzing" @click="analyze">AI 分析失败</el-button>
      <el-button @click="toChat">跳对话分析</el-button>
    </div>
    <el-alert v-if="report.message" :title="report.message"
      :type="exec.status === 'passed' ? 'success' : exec.status === 'skipped' ? 'info' : 'error'"
      :closable="false" style="margin-bottom:12px" />
    <p style="color:#909399">
      环境 {{ report.environment_name }} · {{ report.started_at }} · 耗时 {{ report.duration_ms }}ms ·
      步骤通过 {{ report.summary?.passed_steps }}/{{ report.summary?.total_steps }} ·
      断言通过 {{ report.summary?.passed_assertions }}/{{ report.summary?.total_assertions }} ·
      敏感字段已脱敏
    </p>

    <el-card v-if="analysis" shadow="never" style="margin-bottom:12px;border-color:#e6a23c">
      <template #header><strong>AI 失败分析：{{ analysis.category_label }}</strong>
        <el-tag size="small" type="warning">置信度 {{ analysis.confidence }} · {{ analysis.ai_mode }}</el-tag>
      </template>
      <p>{{ analysis.reason }}</p>
      <p v-if="analysis.evidence?.length">证据：</p>
      <ul><li v-for="e in analysis.evidence" :key="e">{{ e }}</li></ul>
      <p v-if="analysis.suggestions?.length">建议：</p>
      <ul><li v-for="s in analysis.suggestions" :key="s">{{ s }}</li></ul>
      <el-button type="warning" :loading="savingLesson" @click="saveLesson">
        确认分流并存入知识库（失败教训）</el-button>
      <DraftCard v-if="lessonDraftId" :draft-id="lessonDraftId" :refresh-key="0" />
    </el-card>

    <el-collapse v-model="openSteps">
      <el-collapse-item v-for="(step, i) in flatSteps" :key="i" :name="i"
        :class="{ 'step-failed': ['failed', 'error'].includes(step.status) }">
        <template #title>
          <el-tag size="small" :type="tagType(step.status)" style="margin-right:8px">{{ label(step.status) }}</el-tag>
          <span :style="{ color: ['failed', 'error'].includes(step.status) ? '#f56c6c' : '' }">
            [{{ phaseLabel(step.phase) }}] {{ step._prefix }}{{ step.name }}
            <template v-if="step.include">（子用例 {{ step.child_case_id }}）</template>
            <template v-if="step.deferred_from">（defer 清理，来自 {{ step.deferred_from }}）</template></span>
          <span style="color:#909399;margin-left:8px">{{ step.api }} · {{ step.duration_ms }}ms
            <template v-if="step.attempts > 1">· 轮询 {{ step.attempts }} 次</template>
            <template v-if="step.relogin">· 401 已重登</template>
            <template v-if="step.ignored">· 清理失败已忽略</template></span>
        </template>
        <el-alert v-if="step.error" :title="step.error" type="error" :closable="false" style="margin-bottom:8px" />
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
          <el-table :data="step.assertions" size="small"
            :row-class-name="({ row }) => row.passed ? '' : 'assert-failed'">
            <el-table-column prop="type" label="类型" width="110" />
            <el-table-column label="路径/列" width="200">
              <template #default="{ row }">{{ row.path || row.column || '' }}</template>
            </el-table-column>
            <el-table-column prop="op" label="op" width="90" />
            <el-table-column label="期望"><template #default="{ row }">{{ fmt(row.expected) }}</template></el-table-column>
            <el-table-column label="实际"><template #default="{ row }">{{ fmt(row.actual) }}</template></el-table-column>
            <el-table-column label="结果" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="row.passed ? 'success' : 'danger'">{{ row.passed ? '通过' : '失败' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="message" label="说明" />
          </el-table>
        </template>
      </el-collapse-item>
    </el-collapse>
  </div>
  <el-alert v-else-if="error" :title="error" type="error" />
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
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
const tagType = (s) => ({ passed: 'success', failed: 'danger', error: 'danger', skipped: 'info' }[s] || 'info')
const phaseLabel = (p) => ({ login: '自动登录', setup: '前置准备', steps: '正式步骤', teardown: '清理' }[p] || p)
const fmt = (v) => v === undefined || v === null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v)
const pretty = (v) => v === undefined || v === null || v === '' ? '（空）'
  : typeof v === 'string' ? v : JSON.stringify(v, null, 2)
function pick(obj, keys) {
  const out = {}
  for (const k of keys) if (obj?.[k] !== undefined && JSON.stringify(obj[k]) !== '{}') out[k] = obj[k]
  return out
}
async function analyze() {
  analyzing.value = true
  try { analysis.value = await api.analyzeExecution(exec.value.id) }
  catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  analyzing.value = false
}
async function saveLesson() {
  savingLesson.value = true
  try {
    const d = await api.failureLesson(exec.value.id, { confirm: true })
    lessonDraftId.value = d.id
    ElMessage.success('失败教训知识草案已生成，采纳后落入知识库')
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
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
  } catch (e) { error.value = e.response?.data?.detail || e.message }
})
</script>
<style scoped>
pre { background: #f5f7fa; padding: 10px; border-radius: 4px; overflow: auto;
  white-space: pre-wrap; word-break: break-all; }
:deep(.step-failed .el-collapse-item__header) { background: #fef0f0; }
:deep(.assert-failed td) { background: #fef0f0 !important; color: #c45656; }
</style>
