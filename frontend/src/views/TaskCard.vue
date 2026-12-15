<template>
  <section class="task-card" data-testid="task-card">
    <!-- 头部：任务名 + 状态 -->
    <header class="task-head">
      <strong>任务 #{{ task.id }} · {{ task.plan?.task_summary || task.task_text }}</strong>
      <UBadge size="sm" :color="statusColor">{{ statusLabel }}</UBadge>
    </header>
    <p v-if="task.plan?.understanding" class="task-understanding">{{ task.plan.understanding }}</p>

    <!-- 步骤列表（计划/进度/汇总共用，状态图标随执行推进） -->
    <ol class="task-steps">
      <li v-for="s in task.steps" :key="s.id" class="task-step">
        <UIcon :name="stepIcon(s.status)" class="step-icon" :class="[`step-${s.status}`,
               { 'animate-spin': s.status === 'running' }]" />
        <div class="step-main">
          <div class="step-line">
            <span class="step-title">{{ s.title }}</span>
            <UBadge size="sm" color="neutral">{{ kindLabel(s.kind) }}</UBadge>
            <span class="step-tool mono-inline">{{ s.tool }}</span>
          </div>
          <p class="step-meta">
            <span v-if="scopeText(s)">{{ scopeText(s) }} · </span>{{ s.estimate }}
            <span v-if="s.progress_total > 1 && s.status !== 'pending'"> · 进度 {{ s.progress_current }}/{{ s.progress_total }}</span>
          </p>
          <UProgress v-if="s.status === 'running' && s.progress_total"
                     :model-value="Math.round(s.progress_current / s.progress_total * 100)"
                     class="step-progress" />
          <p v-if="s.result?.message && s.status === 'done' && s.tool !== 'summarize'" class="step-result">{{ s.result.message }}</p>
          <p v-if="s.status === 'failed' && s.error" class="err-text step-error">失败：{{ s.error }}</p>
          <div v-if="s.status === 'failed' && task.status === 'failed'" class="task-actions">
            <UButton color="primary" variant="solid" size="sm" :loading="acting === 'retry'"
                     @click="stepAction('retry', s)">重试本步</UButton>
            <UButton color="neutral" variant="outline" size="sm" :loading="acting === 'skip'"
                     @click="stepAction('skip', s)">跳过继续</UButton>
          </div>
        </div>
      </li>
    </ol>

    <!-- 待确认：风险 / 提问 / 环境 / 勾选 / 确认取消调整 -->
    <template v-if="task.status === 'awaiting_confirm'">
      <ul v-if="task.plan?.risks?.length" class="task-risks">
        <li v-for="(r, i) in task.plan.risks" :key="i">
          <UIcon name="i-lucide-triangle-alert" class="risk-icon" />{{ r }}
        </li>
      </ul>

      <div v-for="q in textQuestions" :key="q.id" class="question-box">
        <p class="question-text"><b>{{ q.question }}</b>
          <UBadge v-if="q.severity === 'high'" size="sm" color="error" class="ml-1">必须回答</UBadge></p>
        <p v-if="q.why" class="muted question-why">{{ q.why }}</p>
        <div class="question-row">
          <div class="question-input">
            <UInput v-model="answers[q.id]" class="w-full" placeholder="填写回答（确认时一并提交）" />
          </div>
          <UButton v-if="q.suggested_default" color="success" variant="outline" size="sm"
                   @click="answers[q.id] = q.suggested_default">
            采纳建议：{{ q.suggested_default }}</UButton>
        </div>
      </div>

      <div v-if="needsEnv" class="task-env">
        <span class="env-label">执行环境</span>
        <USelect v-if="task.environments.length > 1" v-model="envId" :items="envOptions"
                 placeholder="请选择执行环境" style="width:240px;max-width:100%" aria-label="执行环境" />
        <span v-else-if="task.environments.length === 1">{{ task.environments[0].name }}
          <span v-if="task.environments[0].is_production" class="err-text">（生产环境）</span></span>
        <span v-else class="err-text">项目还没有环境，先到「环境」页创建后再确认</span>
      </div>

      <div v-if="task.requires_write_confirm" class="task-check">
        <UCheckbox v-model="confirmWrite" label="我确认巡检包含写接口（POST/PUT/DELETE 等），可以发出真实请求" />
      </div>
      <div v-if="prodConfirmNeeded" class="task-check">
        <UCheckbox v-model="confirmProd" label="我确认目标是生产环境，仍要执行" />
      </div>

      <div v-if="showAdjust" class="task-adjust">
        <UTextarea v-model="adjustText" :rows="2" class="w-full"
                   placeholder="写调整意见，如：只巡检交易模块 / 换到测试环境 / 失败的先别生成用例" />
      </div>
      <div class="task-actions">
        <UButton color="primary" variant="solid" :loading="acting === 'confirm'" @click="confirm">
          确认执行</UButton>
        <UButton v-if="!showAdjust" color="neutral" variant="outline" @click="showAdjust = true">
          调整计划</UButton>
        <UButton v-else color="primary" variant="outline" :loading="acting === 'adjust'"
                 @click="submitAdjust">发送调整意见</UButton>
        <UButton color="neutral" variant="outline" :loading="acting === 'cancel'" @click="cancel">
          取消计划</UButton>
      </div>
    </template>

    <!-- 运行中：总进度 + 取消 -->
    <template v-else-if="task.status === 'running'">
      <p class="muted task-running-meta">
        已完成步骤 {{ doneSteps }}/{{ task.steps.length }}<span v-if="elapsed"> · 已用时 {{ elapsed }}</span>
        <span v-if="task.cancel_requested"> · 已请求取消，当前步骤在检查点停下</span>
      </p>
      <div class="task-actions">
        <UButton color="error" variant="outline" size="sm" :loading="acting === 'cancel'"
                 :disabled="task.cancel_requested" @click="cancel">取消任务</UButton>
      </div>
    </template>

    <!-- 失败停下：重试/跳过在步骤行内，这里给取消 -->
    <div v-else-if="task.status === 'failed'" class="task-actions">
      <UButton color="error" variant="outline" size="sm" :loading="acting === 'cancel'"
               @click="cancel">取消任务</UButton>
    </div>

    <!-- 完成汇总 -->
    <template v-else>
      <p v-if="task.result_summary" class="task-summary">{{ task.result_summary }}</p>
      <p v-if="draftCount" class="muted">
        产出 {{ draftCount }} 条草案，见对话中的草案卡，逐条采纳或点上方「全部采纳」后落盘。</p>

      <template v-if="inspection">
        <div class="inspect-stats">
          <UBadge color="neutral">共 {{ inspection.total }} 个接口</UBadge>
          <UBadge color="success">通过 {{ inspection.passed }}</UBadge>
          <UBadge :color="inspection.failed ? 'error' : 'neutral'">失败 {{ inspection.failed }}</UBadge>
          <UBadge color="warning">跳过 {{ inspection.skipped }}</UBadge>
          <span v-if="categoryText" class="muted">{{ categoryText }}</span>
        </div>
        <div class="task-actions">
          <UButton color="neutral" variant="outline" size="sm" :loading="reportLoading"
                   @click="toggleReport">
            {{ reportOpen ? '收起巡检清单' : '展开巡检失败清单' }}</UButton>
        </div>
        <template v-if="reportOpen">
          <div class="report-filter">
            <span class="muted">清单范围</span>
            <USelect v-model="reportStatus" :items="reportStatusOptions" style="width:140px"
                     aria-label="巡检清单范围" @update:model-value="loadReport(1)" />
            <span class="muted">共 {{ reportTotal }} 条</span>
          </div>
          <p v-if="!reportItems.length" class="muted">这个范围下没有接口。</p>
          <template v-for="row in reportRows" :key="row.key">
            <p v-if="row.group" class="report-group">{{ row.group }}<span class="muted">（{{ row.count }} 条）</span></p>
            <div v-else class="report-row">
              <div class="report-main">
                <div class="report-line">
                  <UBadge size="sm" :color="row.item.method === 'GET' ? 'info' : 'primary'">
                    {{ row.item.method }}</UBadge>
                  <span class="mono-inline report-path">{{ row.item.path }}</span>
                  <UBadge size="sm" :color="row.item.status === 'failed' ? 'error' : 'warning'">
                    {{ categoryLabel(row.item.category) }}</UBadge>
                  <span v-if="row.item.status_code" class="muted">HTTP {{ row.item.status_code }}</span>
                </div>
                <p class="report-msg">{{ row.item.summary ? row.item.summary + ' · ' : '' }}{{ row.item.message }}</p>
              </div>
              <UButton v-if="row.item.status === 'failed'" color="neutral" variant="outline" size="sm"
                       @click="genCase(row.item)">生成用例</UButton>
            </div>
          </template>
          <div v-if="reportTotal > reportPageSize" class="report-pager">
            <UPagination v-model:page="reportPage" :total="reportTotal"
                         :items-per-page="reportPageSize" :sibling-count="1"
                         @update:page="loadReport" />
            <span class="muted">第 {{ reportPage }} / {{ Math.ceil(reportTotal / reportPageSize) }} 页</span>
          </div>
        </template>
      </template>
    </template>
  </section>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { message, errText } from '../ui'
import { api } from '../api'

const props = defineProps({ task: { type: Object, required: true } })
const emit = defineEmits(['changed', 'send'])
const task = ref(props.task)
const acting = ref('')
const answers = ref({})
const envId = ref(null)
const confirmWrite = ref(false), confirmProd = ref(false)
const showAdjust = ref(false), adjustText = ref('')
const now = ref(Date.now())
let pollTimer = null, terminalEmitted = false

watch(() => props.task, (t) => { if (t && t.id === task.value.id) task.value = t })

const statusLabel = computed(() => ({
  awaiting_confirm: '待确认', running: '运行中', done: '已完成', partial: '部分完成',
  failed: '已失败', cancelled: '已取消',
}[task.value.status] || task.value.status))
const statusColor = computed(() => ({
  awaiting_confirm: 'warning', running: 'primary', done: 'success', partial: 'warning',
  failed: 'error', cancelled: 'neutral',
}[task.value.status] || 'neutral'))
const doneSteps = computed(() =>
  task.value.steps.filter(s => ['done', 'skipped'].includes(s.status)).length)
const elapsed = computed(() => {
  if (!task.value.started_at) return ''
  const sec = Math.max(0, Math.floor((now.value - new Date(task.value.started_at)) / 1000))
  return sec < 60 ? `${sec} 秒` : `${Math.floor(sec / 60)} 分 ${sec % 60} 秒`
})
const textQuestions = computed(() =>
  (task.value.plan?.questions || []).filter(q => q.category !== 'environment'))
const needsEnv = computed(() =>
  task.value.steps.some(s => ['inspect_apis', 'run_api_cases', 'rerun_failed'].includes(s.tool)))
const envOptions = computed(() => task.value.environments.map(e => ({
  label: e.name + (e.is_production ? '（生产）' : '') + (e.has_login_config ? ' · 自动登录' : ''),
  value: e.id,
})))
const selectedEnv = computed(() =>
  task.value.environments.find(e => e.id === envId.value) || null)
const prodConfirmNeeded = computed(() =>
  task.value.requires_production_confirm || !!selectedEnv.value?.is_production)
const draftCount = computed(() => task.value.steps.reduce(
  (n, s) => n + (s.result?.draft_ids?.length || 0), 0))
const inspection = computed(() => {
  const s = task.value.steps.find(x => x.tool === 'inspect_apis' && x.result?.total != null)
  return s ? s.result : null
})
const categoryText = computed(() => {
  const by = inspection.value?.by_category || {}
  return Object.entries(by).filter(([k]) => k !== 'passed')
    .map(([k, v]) => `${categoryLabel(k)} ${v}`).join(' · ')
})

function kindLabel(k) {
  return { readonly: '只读', draft: '草案', execute: '执行', model: '模型' }[k] || k
}
function stepIcon(status) {
  return { pending: 'i-lucide-circle', running: 'i-lucide-loader-circle',
           done: 'i-lucide-circle-check', failed: 'i-lucide-circle-x',
           skipped: 'i-lucide-skip-forward' }[status] || 'i-lucide-circle'
}
function categoryLabel(c) {
  return { passed: '通过', http_4xx: '4xx', http_5xx: '5xx', structure: '结构不符',
           auth: '登录失败', network: '网络错误', timeout: '超时',
           skipped: '跳过', cancelled: '已取消' }[c] || c
}
function scopeText(s) {
  const sc = s.scope || {}
  const parts = []
  if (sc.total != null && s.tool !== 'summarize') parts.push(`范围 ${sc.total}`)
  if (sc.by_service && Object.keys(sc.by_service).length > 1)
    parts.push(Object.entries(sc.by_service).map(([k, v]) => `${k} ${v}`).join('、'))
  if (sc.write_methods?.length) parts.push(`含写接口 ${sc.write_methods.join('/')}`)
  return parts.join(' · ')
}

function initForm() {
  for (const q of task.value.plan?.questions || [])
    if (q.answer) answers.value[q.id] = q.answer
  const planned = task.value.steps.map(s => s.scope?.environment_id || s.args?.environment_id)
    .find(Boolean)
  envId.value = planned || (task.value.environments.length === 1
    ? task.value.environments[0].id : null)
}

async function act(name, fn, after) {
  acting.value = name
  try {
    task.value = await fn()
    if (after) after()
    emit('changed')
  } catch (e) { message.error(errText(e)) }  // 门禁 409 直接报人话
  acting.value = ''
}
function confirm() {
  act('confirm', () => api.confirmTask(task.value.id, {
    environment_id: envId.value || null,
    confirm_write_methods: confirmWrite.value,
    confirm_production: confirmProd.value,
    answers: textQuestions.value
      .filter(q => (answers.value[q.id] || '').trim())
      .map(q => ({ id: q.id, answer: answers.value[q.id].trim(), status: 'answered' })),
  }), () => message.success(`任务 #${task.value.id} 开始执行`))
}
function cancel() {
  act('cancel', () => api.cancelTask(task.value.id))
}
function stepAction(kind, s) {
  act(kind, () => kind === 'retry'
    ? api.retryTaskStep(task.value.id, s.id)
    : api.skipTaskStep(task.value.id, s.id))
}
function submitAdjust() {
  const text = adjustText.value.trim()
  if (!text) return message.warning('先写调整意见')
  emit('send', text)  // 调整走发消息，后端带原计划重新规划
}

// 运行中 2 秒轮询；到终态/失败停轮询并通知对话页刷新消息与草案
async function poll() {
  now.value = Date.now()
  try {
    const t = await api.task(task.value.id)
    task.value = t
    if (t.status !== 'running' && !terminalEmitted) {
      terminalEmitted = true
      stopPoll()
      emit('changed')
    }
  } catch { /* 轮询失败静默，下一轮再试 */ }
}
function startPoll() {
  stopPoll()
  if (task.value.status === 'running') pollTimer = setInterval(poll, 2000)
}
function stopPoll() { if (pollTimer) { clearInterval(pollTimer); pollTimer = null } }
watch(() => task.value.status, startPoll)

// 巡检报告：失败清单分页 + 按模块分组
const reportOpen = ref(false), reportLoading = ref(false)
const reportStatus = ref('failed'), reportPage = ref(1), reportPageSize = 20
const reportItems = ref([]), reportTotal = ref(0)
const reportStatusOptions = [
  { label: '只看失败', value: 'failed' }, { label: '只看跳过', value: 'skipped' },
  { label: '全部结果', value: 'all' },
]
const reportRows = computed(() => {
  const counts = {}
  reportItems.value.forEach(r => {
    const g = `${r.service} / ${r.module}`; counts[g] = (counts[g] || 0) + 1
  })
  const out = []; let last = null
  for (const item of reportItems.value) {
    const g = `${item.service} / ${item.module}`
    if (g !== last) { out.push({ key: 'g-' + g, group: g, count: counts[g] }); last = g }
    out.push({ key: item.api_key, item })
  }
  return out
})
async function loadReport(page) {
  reportPage.value = page || 1
  reportLoading.value = true
  try {
    const r = await api.taskReport(task.value.id, {
      page: reportPage.value, page_size: reportPageSize,
      status: reportStatus.value === 'all' ? '' : reportStatus.value })
    reportItems.value = r.items || []
    reportTotal.value = r.items_total || 0
  } catch (e) { message.error(errText(e)) }
  reportLoading.value = false
}
function toggleReport() {
  reportOpen.value = !reportOpen.value
  if (reportOpen.value && !reportItems.value.length) loadReport(1)
}
function genCase(item) {
  // 发对话消息触发新任务（避开「接口用例」专职分流词，走通用任务规划）
  emit('send', `给巡检失败的接口 ${item.api_key} 补一条用例（失败原因：${item.message}）`)
}

onMounted(() => { initForm(); startPoll() })
onBeforeUnmount(stopPoll)
</script>

<style scoped>
.task-card { margin-top: 16px; border: 1px solid #e8e8ed; border-left: 2px solid #0e6b5c;
  border-radius: 16px; padding: 20px 24px; background: #fff;
  animation: rise-in 240ms var(--ease-spring) both; }
.task-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.task-understanding { margin: 8px 0 0; color: #111111; line-height: 1.65; }
.task-steps { list-style: none; padding: 0; margin: 16px 0 0; }
.task-step { display: flex; gap: 12px; padding: 12px 0; border-top: 1px solid #ececf0; }
.task-step:first-child { border-top: none; padding-top: 4px; }
.step-icon { width: 20px; height: 20px; flex: none; margin-top: 2px; color: #86868b; }
.step-running { color: #0e6b5c; }
.step-done { color: #0e6b5c; }
.step-failed { color: #c0392b; }
.step-main { flex: 1; min-width: 0; }
.step-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.step-title { font-weight: 600; }
.step-tool { color: #86868b; font-size: 12.5px; }
.mono-inline { font-family: var(--font-mono); word-break: break-all; }
.step-meta { margin: 4px 0 0; color: #6e6e73; font-size: 13px; }
.step-progress { margin-top: 8px; }
.step-result { margin: 4px 0 0; color: #0e6b5c; font-size: 13px; }
.step-error { margin: 4px 0 0; font-size: 13px; }
.task-risks { list-style: none; padding: 0; margin: 8px 0 0; }
.task-risks li { display: flex; gap: 8px; align-items: flex-start; color: #c0392b;
  font-size: 13.5px; margin: 6px 0; }
.risk-icon { width: 16px; height: 16px; flex: none; margin-top: 2px; }
.question-box { border: 1px solid #e8e8ed; border-radius: 16px; padding: 16px 20px;
  margin: 12px 0 0; }
.question-text { margin: 0; }
.question-why { margin: 4px 0 0; font-size: 13px; }
.question-row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; align-items: center; }
.question-input { flex: 1; min-width: 200px; }
.task-env { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: 16px; }
.env-label { font-weight: 600; font-size: 13px; }
.task-check { margin-top: 12px; }
.task-adjust { margin-top: 16px; }
.task-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 16px; }
.task-running-meta { margin: 8px 0 0; font-size: 13px; }
.task-summary { margin: 12px 0 0; line-height: 1.65; }
.inspect-stats { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-top: 16px; }
.report-filter { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 16px; }
.report-group { font-weight: 600; font-size: 13px; margin: 16px 0 4px; }
.report-row { display: flex; gap: 12px; align-items: flex-start; padding: 10px 0;
  border-top: 1px solid #ececf0; }
.report-main { flex: 1; min-width: 0; }
.report-line { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.report-path { font-size: 13px; }
.report-msg { margin: 4px 0 0; color: #6e6e73; font-size: 13px; word-break: break-all; }
.report-pager { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-top: 16px; }
@media (max-width: 820px) {
  .task-card { padding: 16px; }
  .question-input { min-width: 0; flex-basis: 100%; }
}
</style>
