<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <UButton color="primary" variant="solid" :loading="syncing" @click="sync">同步 Apifox</UButton>
      <UButton color="neutral" variant="outline" :loading="detecting" @click="detect">本地变更检测</UButton>
      <UButton color="neutral" variant="outline" @click="openConfig">Apifox 服务配置</UButton>
      <span class="muted">{{ serviceNames.length ? `已配置：${serviceNames.join('、')}` : '未配置 Apifox 服务' }}</span>
      <UBadge color="warning" v-if="pendingImpacts.length">
        待处理影响 {{ pendingImpacts.length }}</UBadge>
    </div>
    <UAlert v-if="warning" color="warning" :title="warning" style="margin-bottom:14px" variant="subtle" />

    <UCard v-if="lastChanges.length" class="mb-4">
      <template #header><strong>最近同步变更清单</strong></template>
      <p v-for="(t, i) in lastChanges" :key="i" style="margin:4px 0">
        <UBadge size="sm" :color="t.includes('删除接口') ? 'error' : 'neutral'">{{ t }}</UBadge>
      </p>
    </UCard>

    <UCard style="margin-bottom:14px;border-radius:16px">
      <template #header>
        <strong>变更影响清单</strong>
        <URadioGroup v-model="impactFilter" orientation="horizontal" class="ml-3 inline-flex"
                     :items="[{ label: '待处理', value: 'pending' }, { label: '全部', value: '' }]"
                     @update:model-value="loadImpacts" />
      </template>
      <UEmpty v-if="!impacts.length" title="暂无影响项" />
      <div v-else class="overflow-x-auto"><UTable :columns="impactColumns" :data="impacts" /></div>
      <DraftCard v-if="syncDraftId" :draft-id="syncDraftId" :refresh-key="draftKey" @changed="onDraftChanged" />
    </UCard>

    <div class="page-card overflow-x-auto">
      <UTable :columns="columns" :data="rows" :ui="{ tr: 'cursor-pointer' }"
              @select="(e, row) => open(row.original)" />
    </div>
    <USlideover v-model:open="show" :title="detail?.api_key || ''" :ui="{ content: 'max-w-2xl' }">
      <template #body>
        <template v-if="detail">
          <template v-for="sec in sections" :key="sec.key">
            <h4>{{ sec.label }}</h4>
            <UTable :columns="fieldColumns" :data="detail[sec.key]" />
          </template>
        </template>
      </template>
    </USlideover>

    <UModal v-model:open="showConfig" title="Apifox 服务配置" :ui="{ content: 'max-w-2xl' }">
      <template #body>
      <UAlert v-if="warning" color="warning" :title="warning" style="margin-bottom:12px" variant="subtle" />
      <div v-for="(row, i) in configRows" :key="i" class="config-row">
        <UInput v-model="row.name" placeholder="服务名，如 vonci" style="width:150px" />
        <UInput v-model="row.share_url" placeholder="Apifox 分享链接" style="flex:1;min-width:140px" />
        <UInput v-model="row.password" type="password" :placeholder="row.password_set ? '已设置（*** 保留原密码）' : '分享密码'" style="width:190px" />
        <UBadge v-if="row.password_set" size="sm" :color="row.encrypted ? 'success' : 'warning'">
          {{ row.encrypted ? '已加密' : '明文' }}</UBadge>
        <UButton color="neutral" variant="outline" size="sm" @click="configRows.splice(i, 1)">删除</UButton>
      </div>
      <UButton color="neutral" variant="outline" size="sm" @click="configRows.push({ name: '', share_url: '', password: '' })">加一个服务</UButton>
      </template>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <UButton color="neutral" variant="outline" @click="showConfig = false">取消</UButton>
          <UButton color="primary" variant="solid" @click="saveConfig">保存</UButton>
        </div>
      </template>
    </UModal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { badge, btn, space } from '../render'
import { message, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), detail = ref(null), show = ref(false)
const impacts = ref([]), impactFilter = ref('pending')
const lastChanges = ref([]), warning = ref(''), serviceNames = ref([])
const syncing = ref(false), detecting = ref(false), acting = ref(null)
const syncDraftId = ref(null), draftKey = ref(0)
const showConfig = ref(false), configRows = ref([])
const sections = [
  { key: 'path_params', label: '路径参数' }, { key: 'query', label: 'Query 参数' },
  { key: 'headers', label: '请求头' }, { key: 'body_fields', label: '请求体字段' },
  { key: 'response_fields', label: '响应字段' },
]
const pendingImpacts = computed(() => impacts.value.filter(i => i.status === 'pending'))
const isApiRemoved = (row) => (row.detail?.changes || []).some(c => c.change_type === 'api_removed')
const err = (e) => message.error(errText(e))

const columns = [
  { accessorKey: 'service', header: '服务' },
  { id: 'method', header: '方法', cell: ({ row }) =>
      badge(row.original.method === 'GET' ? 'info' : 'primary', row.original.method) },
  { accessorKey: 'path', header: '路径' },
  { accessorKey: 'summary', header: '说明' },
]
const fieldColumns = [
  { accessorKey: 'path', header: '字段' },
  { accessorKey: 'type', header: '类型' },
  { id: 'required', header: '必填', cell: ({ row }) => row.original.required ? '是' : '' },
  { accessorKey: 'description', header: '说明' },
]
const impactColumns = [
  { id: 'source', header: '来源', cell: ({ row }) => h('div', [
      { contract: '接口库变更', functional_case: '功能用例变更', reference: '引用文件变更' }[row.original.source_type] || row.original.source_type,
      h('div', { class: 'muted' }, row.original.source_id) ]) },
  { accessorKey: 'affected_asset_id', header: '受影响' },
  { id: 'summary', header: '变更说明', cell: ({ row }) => h('span', [
      row.original.is_breaking ? badge('error', '破坏性', { class: 'mr-1.5' }) : null,
      row.original.summary ]) },
  { id: 'status', header: '状态', cell: ({ row }) =>
      badge({ pending: 'warning', resolved: 'success', ignored: 'neutral' }[row.original.status],
        { pending: '待处理', resolved: '已同步', ignored: '已忽略' }[row.original.status]) },
  { id: 'ops', header: '操作', cell: ({ row }) => row.original.status !== 'pending' ? null
      : h('div', [
          space([
            btn('AI 同步', { color: 'primary', variant: 'solid', loading: acting.value === row.original.id,
              disabled: isApiRemoved(row.original), onClick: () => aiSync(row.original) }),
            btn('确认无需修改', { loading: acting.value === row.original.id, onClick: () => ack(row.original) }),
            btn('忽略', { loading: acting.value === row.original.id, onClick: () => ignore(row.original) }),
          ]),
          isApiRemoved(row.original) ? h('div', { class: 'err-text' }, '接口已删除，等人工处理') : null,
        ]) },
]
async function load() {
  if (!props.pid) return
  rows.value = await api.contracts(props.pid)
  const cfg = await api.apifoxServices(props.pid)
  serviceNames.value = Object.keys(cfg.services)
  warning.value = cfg.warning || ''
  const syncs = await api.contractSyncs(props.pid)
  lastChanges.value = syncs[0]?.diff?.change_texts || []
  await loadImpacts()
}
async function loadImpacts() {
  impacts.value = await api.impacts(props.pid, impactFilter.value)
}
async function open(row) { detail.value = await api.contractDetail(props.pid, row.api_key); show.value = true }

function showResult(r, label) {
  const changes = r.results.flatMap(x => x.change_texts || [])
  const imps = r.results.flatMap(x => x.impacts || [])
  lastChanges.value = changes
  message.success(`${label}完成：${changes.length} 项变更，${imps.length} 条受影响用例`)
  load()
}
async function sync() {
  syncing.value = true
  try { showResult(await api.syncContracts(props.pid), 'Apifox 同步') } catch (e) { err(e) }
  syncing.value = false
}
async function detect() {
  detecting.value = true
  try {
    const r = await api.detectContracts(props.pid)
    if (!r.results.length) message.info(r.message || '无变更')
    else showResult(r, '本地变更检测')
  } catch (e) { err(e) }
  detecting.value = false
}
async function aiSync(row) {
  acting.value = row.id
  try {
    const r = await api.impactSyncDraft(props.pid, row.id)
    syncDraftId.value = r.draft.id
    draftKey.value++
    message.success(`已生成 ${row.affected_asset_id} 同步草案，采纳后影响关闭`)
  } catch (e) { err(e) }
  acting.value = null
}
async function ack(row) {
  acting.value = row.id
  try {
    await api.impactAck(props.pid, row.id)
    message.success(`${row.affected_asset_id} 已确认无需修改，covers 已刷齐`)
    load()
  } catch (e) { err(e) }
  acting.value = null
}
async function ignore(row) {
  acting.value = row.id
  try { await api.impactIgnore(props.pid, row.id); load() } catch (e) { err(e) }
  acting.value = null
}
function onDraftChanged() { draftKey.value++; load() }

async function openConfig() {
  const cfg = await api.apifoxServices(props.pid)
  warning.value = cfg.warning || ''
  configRows.value = Object.entries(cfg.services).map(([name, v]) => ({
    name, share_url: v.share_url, password: v.password_set ? '***' : '',
    password_set: v.password_set, encrypted: v.encrypted,
  }))
  if (!configRows.value.length) configRows.value.push({ name: '', share_url: '', password: '' })
  showConfig.value = true
}
async function saveConfig() {
  const services = {}
  for (const r of configRows.value) {
    if (r.name.trim()) services[r.name.trim()] = { share_url: r.share_url.trim(), password: r.password }
  }
  try {
    const cfg = await api.saveApifoxServices(props.pid, services)
    warning.value = cfg.warning || ''
    serviceNames.value = Object.keys(cfg.services)
    showConfig.value = false
    message.success('Apifox 服务配置已保存（密码脱敏）')
  } catch (e) { err(e) }
}
onMounted(load)
</script>
<style scoped>
.config-row { display: flex; gap: 8px; margin-bottom: 8px; align-items: center; flex-wrap: wrap; }
</style>
