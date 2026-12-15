<template>
  <n-alert v-if="!pid" type="info" title="请先选择或新建项目" />
  <template v-else>
    <div class="toolbar">
      <span>执行环境</span>
      <n-select v-model:value="envId" placeholder="选择环境" style="width:220px" :options="envOptions" />
      <n-button @click="$router.push('/environments')">管理环境</n-button>
      <span v-if="!envs.length" class="warn-text">还没有环境，先去环境页新建（指向 dev-mock 或测试环境）</span>
      <span class="spacer" />
      <span>并发数</span>
      <n-input-number v-model:value="concurrency" :min="1" :max="20" size="small" style="width:100px" />
      <n-input v-model:value="batchTags" placeholder="标签筛选（逗号分隔）" size="small" style="width:180px" />
      <n-button type="success" :loading="batchRunning" @click="executeBatch">
        批量执行{{ selected.length ? `（已勾选 ${selected.length} 条）` : batchTags ? '（按标签）' : '（全部）' }}
      </n-button>
    </div>
    <n-card v-if="batch" size="small" style="margin-bottom:14px;border-radius:14px">
      <template #header>
        <strong>批次 #{{ batch.id }}</strong>
        <n-tag size="small" :bordered="false" style="margin-left:8px"
               :type="batch.status === 'completed' ? (batch.failed_count ? 'error' : 'success') : 'warning'">
          {{ batch.status === 'completed' ? '已完成' : '执行中' }}</n-tag>
        <span style="margin-left:12px">进度 {{ batch.finished_count }}/{{ batch.total_count }}
          · 通过 {{ batch.counts.passed }} · 失败 {{ batch.counts.failed + batch.counts.error }}
          · 跳过 {{ batch.counts.skipped }} · 并发 {{ batch.filter.concurrency }}</span>
        <n-progress type="line" :percentage="batch.progress_percent" style="margin-top:8px" />
      </template>
      <n-data-table size="small" :columns="batchColumns" :data="batch.executions"
                    :row-key="r => r.id" :row-props="batchRowProps" :bordered="false" />
      <p v-if="batch.by_functional_case?.length" style="margin:10px 0 0">
        按功能用例汇总：
        <n-tag v-for="f in batch.by_functional_case" :key="f.fc_id" size="small" :bordered="false"
               style="margin-right:6px"
               :type="f.status === 'passed' ? 'success' : f.status === 'failed' ? 'error' : 'warning'">
          {{ f.fc_id }} 通过 {{ f.passed }}/{{ f.total }}</n-tag>
      </p>
    </n-card>
    <n-data-table :columns="columns" :data="rows" :row-key="r => r.id" :row-props="rowProps"
                  v-model:checked-row-keys="checkedKeys" :bordered="false" class="page-card"
                  :scroll-x="1080" />
    <n-drawer v-model:show="show" width="min(720px,94vw)">
      <n-drawer-content :title="detail ? detail.id + ' ' + detail.title : ''" closable>
        <template v-if="detail">
          <h4>执行历史</h4>
          <n-data-table size="small" :columns="historyColumns" :data="history"
                        :row-key="r => r.id" :row-props="batchRowProps" :bordered="false"
                        style="margin-bottom:16px" />
          <pre class="mono">{{ detail.raw_yaml }}</pre>
        </template>
      </n-drawer-content>
    </n-drawer>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NSelect, NButton, NInput, NInputNumber, NCard, NTag, NProgress,
         NDataTable, NDrawer, NDrawerContent, NSpace } from 'naive-ui'
import { message, errText } from '../ui'
import { api } from '../api'
const props = defineProps({ pid: Number })
const router = useRouter()
const rows = ref([]), detail = ref(null), show = ref(false)
const envs = ref([]), envId = ref(null), running = ref(null)
const lastExec = ref({}), history = ref([])
const checkedKeys = ref([]), concurrency = ref(2), batchTags = ref('')
const batch = ref(null), batchRunning = ref(false)
let batchTimer = null
const label = (s) => ({ passed: '通过', failed: '失败', error: '错误', skipped: '跳过' }[s] || s)
const tagType = (s) => ({ passed: 'success', failed: 'error', error: 'error', skipped: 'default' }[s] || 'default')
const envOptions = computed(() => envs.value.map(e => ({ label: e.name, value: e.id })))
const selected = computed(() => rows.value.filter(r => checkedKeys.value.includes(r.id)))
const statusTag = (s) => h(NTag, { size: 'small', type: tagType(s), bordered: false },
  { default: () => label(s) })

const columns = [
  { type: 'selection' },
  { title: '编号', key: 'id', width: 100 },
  { title: '标题', key: 'title', width: 140, ellipsis: { tooltip: true } },
  { title: '版本', key: 'version', width: 60 },
  { title: '状态', key: 'status', width: 80 },
  { title: '同步状态', key: 'sync', width: 130, render: (row) => h(NSpace, { size: 4 }, { default: () => [
      h(NTag, { size: 'small', bordered: false,
        type: row.coverage_status === 'stale' ? 'error' : row.coverage_status === 'uncovered' ? 'default' : 'success' },
        { default: () => row.coverage_status === 'stale' ? '已过期' : row.coverage_status === 'uncovered' ? '未覆盖' : '已同步' }),
      row.pending_impacts ? h(NTag, { size: 'small', type: 'warning', bordered: false },
        { default: () => `待同步 ${row.pending_impacts}` }) : null,
  ] }) },
  { title: 'include', key: 'include', width: 100, ellipsis: { tooltip: true }, render: (row) => [
      row.includes?.length ? `引用 ${row.includes.join(', ')}` : '',
      row.included_by?.length ? h('span', { class: 'muted' }, ` 被 ${row.included_by.join(', ')} 引用`) : '',
  ] },
  { title: '覆盖验证点', key: 'covers', width: 130, ellipsis: { tooltip: true }, render: (row) => (row.covers || []).map(c => c.point).join(', ') },
  { title: '步骤数', key: 'steps', width: 70,
    render: (row) => (row.setup || []).length + (row.steps || []).length },
  { title: '最近执行', key: 'last', width: 120, render: (row) => lastExec.value[row.id]
      ? h(NTag, { size: 'small', type: tagType(lastExec.value[row.id].status), bordered: false,
          style: 'cursor:pointer',
          onClick: (e) => { e.stopPropagation(); router.push(`/reports/${lastExec.value[row.id].id}`) } },
          { default: () => `#${lastExec.value[row.id].id} ${label(lastExec.value[row.id].status)}` })
      : h('span', { class: 'muted' }, '未执行') },
  { title: '操作', key: 'ops', width: 165, render: (row) => h(NSpace, { size: 6 }, { default: () => [
      h(NButton, { size: 'small', type: 'primary', loading: running.value === row.id,
        onClick: (e) => { e.stopPropagation(); execute(row) } }, { default: () => '执行' }),
      h(NButton, { size: 'small',
        onClick: (e) => { e.stopPropagation(); toChat(row) } }, { default: () => '对话调整' }),
  ] }) },
]
const batchColumns = [
  { title: '接口用例', key: 'api_case_id', width: 120 },
  { title: '结果', key: 'status', width: 100, render: (row) => statusTag(row.status) },
  { title: '账号池账号', key: 'accounts', width: 160,
    render: (row) => Object.values(row.summary?.picked_accounts || {}).join(', ') || '-' },
  { title: '断言', key: 'assertions', width: 100,
    render: (row) => `${row.summary?.passed_assertions ?? '-'}/${row.summary?.total_assertions ?? '-'}` },
  { title: '说明', key: 'message', render: (row) => row.summary?.message || '' },
]
const historyColumns = [
  { title: '#', key: 'id', width: 60 },
  { title: '结果', key: 'status', width: 100, render: (row) => statusTag(row.status) },
  { title: '开始时间', key: 'started_at' },
  { title: '断言', key: 'assertions', width: 100,
    render: (row) => `${row.summary?.passed_assertions}/${row.summary?.total_assertions}` },
]
const rowProps = (row) => ({ style: 'cursor:pointer', onClick: () => open(row) })
const batchRowProps = (row) => ({ style: 'cursor:pointer', onClick: () => router.push(`/reports/${row.id}`) })

async function load() {
  if (!props.pid) return
  rows.value = await api.apiCases(props.pid)
  envs.value = await api.environments(props.pid)
  envId.value = Number(localStorage.getItem(`env-${props.pid}`)) || envs.value[0]?.id || null
  const execs = await api.executions(props.pid)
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
async function executeBatch() {
  if (!envId.value) { message.warning('先选择执行环境'); return }
  localStorage.setItem(`env-${props.pid}`, envId.value)
  batchRunning.value = true
  try {
    batch.value = await api.createBatch(props.pid, {
      environment_id: envId.value, concurrency: concurrency.value,
      ac_ids: selected.value.map(r => r.id),
      tags: selected.value.length ? [] : batchTags.value.split(/[,，]/).map(x => x.trim()).filter(Boolean),
    })
    message.success(`批次 #${batch.value.id} 已创建，共 ${batch.value.total_count} 条，并发 ${concurrency.value}`)
    clearInterval(batchTimer)
    batchTimer = setInterval(async () => {
      batch.value = await api.batch(props.pid, batch.value.id)
      if (batch.value.status === 'completed') {
        clearInterval(batchTimer); batchRunning.value = false; load()
        message[batch.value.failed_count ? 'warning' : 'success'](
          `批次 #${batch.value.id} 完成：通过 ${batch.value.passed_count}/${batch.value.total_count}`)
      }
    }, 1000)
  } catch (e) { message.error(errText(e)); batchRunning.value = false }
}
onMounted(load)
</script>
