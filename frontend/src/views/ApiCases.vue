<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <span>执行环境</span>
      <USelect v-model="envId" placeholder="选择环境" style="width:220px" :items="envOptions" />
      <UButton color="neutral" variant="outline" @click="$router.push('/environments')">管理环境</UButton>
      <span v-if="!envs.length" class="warn-text">还没有环境，先新建</span>
      <span class="spacer" />
      <span>并发数</span>
      <UInputNumber v-model="concurrency" :min="1" :max="20" size="sm" style="width:100px" />
      <UInput v-model="batchTags" placeholder="标签筛选（逗号分隔）" size="sm" style="width:180px" />
      <UButton color="primary" variant="solid" :loading="batchRunning" :disabled="!allTotal || !envs.length" @click="executeBatch">
        批量执行{{ selectedIds.length ? `（已勾选 ${selectedIds.length} 条）` : batchTags ? '（按标签）' : '（全部）' }}
      </UButton>
    </div>
    <div class="toolbar">
      <UInput v-model="keyword" placeholder="搜索：编号 / 标题 / 标签 / 覆盖功能用例 / 接口路径" class="w-80 max-w-[80vw]"
              icon="i-lucide-search" @update:model-value="onKeyword" />
      <span v-if="selectedIds.length" class="muted">已勾选 {{ selectedIds.length }} 条（跨页保留，批量执行按勾选）</span>
      <UButton v-if="selectedIds.length" color="neutral" variant="ghost" size="sm"
               @click="rowSelection = {}">清空勾选</UButton>
    </div>
    <UCard v-if="batch" style="margin-bottom:24px;border-radius:16px">
      <template #header>
        <strong>批次 #{{ batch.id }}</strong>
        <UBadge size="sm" style="margin-left:8px" :color="batch.status === 'completed' ? (batch.failed_count ? 'error' : 'success') : 'warning'">
          {{ batch.status === 'completed' ? '已完成' : batch.status === 'cancelled' ? '已取消' : '执行中' }}</UBadge>
        <span style="margin-left:12px">进度 {{ batch.finished_count }}/{{ batch.total_count }}
          · 通过 {{ batch.counts.passed }} · 失败 {{ batch.counts.failed + batch.counts.error }}
          · 跳过 {{ batch.counts.skipped }} · 并发 {{ batch.filter.concurrency }}</span>
        <UButton v-if="batch.status === 'running'" color="error" variant="outline"
                 size="sm" style="margin-left:12px" @click="cancelBatch">取消批次</UButton>
        <UButton v-if="batch.status === 'completed' && batch.failed_count" color="primary" variant="outline"
                 size="sm" style="margin-left:12px" :loading="batchRunning" @click="rerunFailed">
          重跑失败（{{ batch.failed_count }} 条）</UButton>
        <UProgress :model-value="batch.progress_percent" style="margin-top:8px" />
      </template>
      <UTable empty="暂无数据" :columns="batchColumns" :data="batch.executions" :ui="{ tr: 'cursor-pointer' }"
              @select="(e, row) => router.push(`/reports/${row.original.id}`)" />
      <p v-if="batch.by_functional_case?.length" style="margin:10px 0 0">
        按功能用例汇总：
        <UBadge v-for="f in batch.by_functional_case" :key="f.fc_id" size="sm" style="margin-right:6px" :color="f.status === 'passed' ? 'success' : f.status === 'failed' ? 'error' : 'warning'">
          {{ f.fc_id }} 通过 {{ f.passed }}/{{ f.total }}</UBadge>
      </p>
    </UCard>
    <div class="page-card overflow-x-auto">
      <UTable :loading="loading" :empty="keyword ? '没有匹配的接口用例，换个关键词试试' : '暂无接口用例，去对话里生成'"
              v-model:row-selection="rowSelection" :columns="columns" :data="rows"
              :get-row-id="(r) => r.id" :ui="{ tr: 'cursor-pointer' }"
              @select="(e, row) => open(row.original)" />
    </div>
    <ListPager :page="page" :page-size="pageSize" :total="total" :all-total="allTotal"
               @update:page="(p) => { page = p; loadCases() }"
               @update:page-size="(s) => { pageSize = s; page = 1; loadCases() }" />
    <USlideover v-model:open="show" :title="detail ? detail.id + ' ' + detail.title : ''"
                :ui="{ content: 'max-w-2xl' }">
      <template #body>
        <template v-if="detail">
          <h4>执行历史</h4>
          <UTable empty="暂无数据" :columns="historyColumns" :data="history" class="mb-4" :ui="{ tr: 'cursor-pointer' }"
                  @select="(e, row) => router.push(`/reports/${row.original.id}`)" />
          <div class="flex items-center gap-2 mb-2">
            <UButton size="xs" :color="detailView === 'steps' ? 'primary' : 'neutral'"
                     :variant="detailView === 'steps' ? 'solid' : 'outline'"
                     @click="detailView = 'steps'">步骤视图</UButton>
            <UButton size="xs" :color="detailView === 'yaml' ? 'primary' : 'neutral'"
                     :variant="detailView === 'yaml' ? 'solid' : 'outline'"
                     @click="detailView = 'yaml'">原始 YAML</UButton>
          </div>
          <ApiSteps v-if="detailView === 'steps'" :payload="detail" />
          <pre v-else class="mono">{{ detail.raw_yaml }}</pre>
        </template>
      </template>
    </USlideover>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { badge, btn, space, checkCell, checkHeader } from '../render'
import { message, errText } from '../ui'
import { api } from '../api'
import ApiSteps from './ApiSteps.vue'
import ListPager from '../components/ListPager.vue'
const props = defineProps({ pid: Number })
const router = useRouter()
const rows = ref([]), detail = ref(null), show = ref(false), loading = ref(true)
const keyword = ref(''), page = ref(1), pageSize = ref(50), total = ref(0), allTotal = ref(0)
let kwTimer = null
function onKeyword() { clearTimeout(kwTimer); kwTimer = setTimeout(() => { page.value = 1; loadCases() }, 300) }
const envs = ref([]), envId = ref(null), running = ref(null)
const lastExec = ref({}), history = ref([])
const rowSelection = ref({}), concurrency = ref(2), batchTags = ref('')
const batch = ref(null), batchRunning = ref(false), detailView = ref('steps')
let batchTimer = null
const label = (s) => ({ passed: '通过', failed: '失败', error: '错误', skipped: '跳过' }[s] || s)
const tagType = (s) => ({ passed: 'success', failed: 'error', error: 'error', skipped: 'neutral' }[s] || 'neutral')
const envOptions = computed(() => envs.value.map(e => ({ label: e.name, value: e.id })))
// 勾选按 id 存 rowSelection，翻页/搜索不清空，跨页保留；批量执行语义不变
const selectedIds = computed(() => Object.keys(rowSelection.value).filter(id => rowSelection.value[id]))
const statusTag = (s) => badge(tagType(s), label(s))
const hasInclude = computed(() => rows.value.some(r => r.includes?.length || r.included_by?.length))
const columns = computed(() => [
  { id: 'select', header: ({ table }) => checkHeader(table), cell: ({ row }) => checkCell(row) },
  { accessorKey: 'id', header: '编号', size: 92, meta: { class: { th: 'w-[92px]', td: 'w-[92px] whitespace-nowrap' } } },
  { accessorKey: 'title', header: '标题',
    cell: ({ row }) => h('span', { class: 'block max-w-[230px] truncate', title: row.original.title }, row.original.title) },
  { accessorKey: 'version', header: '版本', size: 56, meta: { class: { th: 'w-14', td: 'w-14' } },
    cell: ({ row }) => row.original.version ?? '—' },
  { accessorKey: 'status', header: '状态', cell: ({ row }) => ({ active: '生效中', deprecated: '已废弃', draft: '草稿' }[row.original.status] || row.original.status) },
  { id: 'sync', header: '同步状态', cell: ({ row }) => { const r = row.original; return space([
      badge(r.coverage_status === 'stale' ? 'error' : r.coverage_status === 'uncovered' ? 'neutral' : 'success',
        r.coverage_status === 'stale' ? '已过期' : r.coverage_status === 'uncovered' ? '未覆盖' : '已同步'),
      ...(r.pending_impacts ? [badge('warning', `待同步 ${r.pending_impacts}`)] : []),
  ]) } },
  ...(hasInclude.value ? [{ id: 'include', header: 'include', cell: ({ row }) => { const r = row.original; return [
      r.includes?.length ? `引用 ${r.includes.join(', ')}` : '',
      r.included_by?.length ? h('span', { class: 'muted' }, ` 被 ${r.included_by.join(', ')} 引用`) : '',
  ] } }] : []),
  { id: 'covers', header: '覆盖验证点',
    cell: ({ row }) => { const pts = (row.original.covers || []).map(c => c.point)
      return h('span', { class: 'block max-w-[130px] truncate', title: pts.join(', ') }, pts.join(', ')) } },
  { id: 'steps', header: '步骤数', size: 64, meta: { class: { th: 'w-16', td: 'w-16' } }, cell: ({ row }) => (row.original.setup || []).length + (row.original.steps || []).length },
  { id: 'last', header: '最近执行', meta: { class: { th: 'w-[104px]', td: 'w-[104px] whitespace-nowrap' } }, cell: ({ row }) => lastExec.value[row.original.id]
      ? badge(tagType(lastExec.value[row.original.id].status),
          `#${lastExec.value[row.original.id].id} ${label(lastExec.value[row.original.id].status)}`,
          { class: 'cursor-pointer', onClick: (e) => { e.stopPropagation(); router.push(`/reports/${lastExec.value[row.original.id].id}`) } })
      : h('span', { class: 'muted' }, '未执行') },
  { id: 'ops', header: '操作', meta: { class: { th: 'w-[168px]', td: 'w-[168px] whitespace-nowrap' } }, cell: ({ row }) => space([
      btn('执行', { color: 'primary', variant: 'solid', loading: running.value === row.original.id,
        onClick: () => execute(row.original) }),
      btn('对话调整', { onClick: () => toChat(row.original) }),
  ]) },
])
const batchColumns = [
  { accessorKey: 'api_case_id', header: '接口用例' },
  { id: 'status', header: '结果', cell: ({ row }) => statusTag(row.original.status) },
  { id: 'accounts', header: '账号池账号',
    cell: ({ row }) => Object.values(row.original.summary?.picked_accounts || {}).join(', ') || '-' },
  { id: 'assertions', header: '断言',
    cell: ({ row }) => `${row.original.summary?.passed_assertions ?? '-'}/${row.original.summary?.total_assertions ?? '-'}` },
  { id: 'message', header: '说明', cell: ({ row }) => row.original.summary?.message || '' },
]
const historyColumns = [
  { accessorKey: 'id', header: '#' },
  { id: 'status', header: '结果', cell: ({ row }) => statusTag(row.original.status) },
  { accessorKey: 'started_at', header: '开始时间' },
  { id: 'assertions', header: '断言',
    cell: ({ row }) => `${row.original.summary?.passed_assertions}/${row.original.summary?.total_assertions}` },
]
async function loadCases() {
  if (!props.pid) return
  loading.value = true
  try {
    const r = await api.apiCases(props.pid, {
      keyword: keyword.value.trim(), page: page.value, page_size: pageSize.value })
    rows.value = r.items; total.value = r.total; allTotal.value = r.all_total; page.value = r.page
  } finally { loading.value = false }
}
async function load() {
  if (!props.pid) return
  const [, envList, execs] = await Promise.all([
    loadCases(), api.environments(props.pid), api.executions(props.pid)])
  envs.value = envList
  envId.value = Number(localStorage.getItem(`env-${props.pid}`)) || envs.value[0]?.id || null
  lastExec.value = {}
  for (const e of execs) if (!lastExec.value[e.api_case_id]) lastExec.value[e.api_case_id] = e
}
async function open(row) {
  detail.value = await api.apiCase(props.pid, row.id)
  history.value = await api.executions(props.pid, row.id)
  show.value = true
}
async function execute(row) {
  if (!envId.value) { message.warning('先选择执行环境'); return }
  localStorage.setItem(`env-${props.pid}`, envId.value)
  running.value = row.id
  try {
    const r = await api.execute(props.pid, { api_case_id: row.id, environment_id: envId.value })
    message[r.status === 'passed' ? 'success' : 'warning'](
      `${row.id} 执行${label(r.status)}（#${r.id}）`)
    router.push(`/reports/${r.id}`)
  } catch (e) { message.error(errText(e)) }
  running.value = null
}
function toChat(row) {
  router.push({ path: '/chat', query: { prefill: `调整接口用例 ${row.id}《${row.title}》：` } })
}
async function cancelBatch() {
  try { await api.cancelBatch(batch.value.id); message.success('已请求取消，未开始的用例将跳过') }
  catch (e) { message.error(errText(e)) }
}
async function rerunFailed() {
  const ids = [...new Set((batch.value?.executions || [])
    .filter(e => ['failed', 'error'].includes(e.status)).map(e => e.api_case_id))]
  if (!ids.length) return
  rowSelection.value = Object.fromEntries(ids.map(id => [id, true]))
  await executeBatch()
}
async function executeBatch() {
  if (!envId.value) { message.warning('先选择执行环境'); return }
  localStorage.setItem(`env-${props.pid}`, envId.value)
  batchRunning.value = true
  try {
    batch.value = await api.createBatch(props.pid, {
      environment_id: envId.value, concurrency: concurrency.value,
      ac_ids: selectedIds.value,
      tags: selectedIds.value.length ? [] : batchTags.value.split(/[,，]/).map(x => x.trim()).filter(Boolean),
    })
    message.success(`批次 #${batch.value.id} 已创建，共 ${batch.value.total_count} 条，并发 ${concurrency.value}`)
    clearInterval(batchTimer)
    batchTimer = setInterval(async () => {
      batch.value = await api.batch(props.pid, batch.value.id)
      if (['completed', 'cancelled'].includes(batch.value.status)) {
        clearInterval(batchTimer); batchRunning.value = false; load()
        if (batch.value.status === 'cancelled') message.info(`批次 #${batch.value.id} 已取消`)
        else message[batch.value.failed_count ? 'warning' : 'success'](
          `批次 #${batch.value.id} 完成：通过 ${batch.value.passed_count}/${batch.value.total_count}`)
      }
    }, 1000)
  } catch (e) { message.error(errText(e)); batchRunning.value = false }
}
onUnmounted(() => { clearInterval(batchTimer); clearTimeout(kwTimer) })
onMounted(load)
</script>
