<template>
  <n-alert v-if="!pid" type="info" title="请先选择或新建项目" />
  <template v-else>
    <div class="toolbar">
      <n-button type="primary" :loading="syncing" @click="sync">同步 Apifox</n-button>
      <n-button :loading="detecting" @click="detect">本地变更检测</n-button>
      <n-button @click="openConfig">Apifox 服务配置</n-button>
      <span class="muted">{{ serviceNames.length ? `已配置：${serviceNames.join('、')}` : '未配置 Apifox 服务' }}</span>
      <n-tag v-if="pendingImpacts.length" type="warning" :bordered="false">
        待处理影响 {{ pendingImpacts.length }}</n-tag>
    </div>
    <n-alert v-if="warning" type="warning" :title="warning" style="margin-bottom:14px" />

    <n-card v-if="lastChanges.length" size="small" title="最近同步变更清单"
            style="margin-bottom:14px;border-radius:14px">
      <p v-for="(t, i) in lastChanges" :key="i" style="margin:4px 0">
        <n-tag size="small" :bordered="false" :type="t.includes('删除接口') ? 'error' : 'default'">{{ t }}</n-tag>
      </p>
    </n-card>

    <n-card size="small" style="margin-bottom:14px;border-radius:14px">
      <template #header>
        <strong>变更影响清单</strong>
        <n-radio-group v-model:value="impactFilter" size="small" style="margin-left:12px"
                       @update:value="loadImpacts">
          <n-radio-button value="pending">待处理</n-radio-button>
          <n-radio-button value="">全部</n-radio-button>
        </n-radio-group>
      </template>
      <n-empty v-if="!impacts.length" description="暂无影响项" />
      <n-data-table v-else size="small" :columns="impactColumns" :data="impacts"
                    :row-key="r => r.id" :bordered="false" :scroll-x="860" />
      <DraftCard v-if="syncDraftId" :draft-id="syncDraftId" :refresh-key="draftKey" @changed="onDraftChanged" />
    </n-card>

    <n-data-table :columns="columns" :data="rows" :row-key="r => r.api_key"
                  :row-props="rowProps" :bordered="false" class="page-card" :scroll-x="760" />
    <n-drawer v-model:show="show" width="min(720px,94vw)">
      <n-drawer-content :title="detail?.api_key || ''" closable>
        <template v-if="detail">
          <template v-for="sec in sections" :key="sec.key">
            <h4>{{ sec.label }}</h4>
            <n-data-table size="small" :columns="fieldColumns" :data="detail[sec.key]"
                          :row-key="r => r.path" :bordered="false" />
          </template>
        </template>
      </n-drawer-content>
    </n-drawer>

    <n-modal v-model:show="showConfig" preset="card" title="Apifox 服务配置"
             style="width:min(720px,94vw)">
      <n-alert v-if="warning" type="warning" :title="warning" style="margin-bottom:12px" />
      <div v-for="(row, i) in configRows" :key="i" class="config-row">
        <n-input v-model:value="row.name" placeholder="服务名，如 vonci" style="width:150px" />
        <n-input v-model:value="row.share_url" placeholder="Apifox 分享链接" style="flex:1;min-width:140px" />
        <n-input v-model:value="row.password" type="password" show-password-on="click"
                 :placeholder="row.password_set ? '已设置（*** 保留原密码）' : '分享密码'" style="width:190px" />
        <n-tag v-if="row.password_set" size="small" :bordered="false"
               :type="row.encrypted ? 'success' : 'warning'">
          {{ row.encrypted ? '已加密' : '明文' }}</n-tag>
        <n-button size="small" @click="configRows.splice(i, 1)">删除</n-button>
      </div>
      <n-button size="small" @click="configRows.push({ name: '', share_url: '', password: '' })">加一个服务</n-button>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <n-button @click="showConfig = false">取消</n-button>
          <n-button type="primary" @click="saveConfig">保存</n-button>
        </div>
      </template>
    </n-modal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { NAlert, NButton, NTag, NCard, NRadioGroup, NRadioButton, NEmpty, NDataTable,
         NDrawer, NDrawerContent, NModal, NInput, NSpace } from 'naive-ui'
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
  { title: '服务', key: 'service', width: 160 },
  { title: '方法', key: 'method', width: 90,
    render: (row) => h(NTag, { size: 'small', bordered: false,
      type: row.method === 'GET' ? 'info' : 'primary' }, { default: () => row.method }) },
  { title: '路径', key: 'path' },
  { title: '说明', key: 'summary' },
]
const fieldColumns = [
  { title: '字段', key: 'path' },
  { title: '类型', key: 'type', width: 90 },
  { title: '必填', key: 'required', width: 60, render: (row) => row.required ? '是' : '' },
  { title: '说明', key: 'description' },
]
const impactColumns = [
  { title: '来源', key: 'source', width: 190, render: (row) => h('div', [
      { contract: '契约变更', functional_case: '功能用例变更', reference: '引用文件变更' }[row.source_type] || row.source_type,
      h('div', { class: 'muted' }, row.source_id) ]) },
  { title: '受影响', key: 'affected_asset_id', width: 110 },
  { title: '变更说明', key: 'summary', render: (row) => h('span', [
      row.is_breaking ? h(NTag, { size: 'small', type: 'error', bordered: false, style: 'margin-right:6px' },
        { default: () => '破坏性' }) : null,
      row.summary ]) },
  { title: '状态', key: 'status', width: 90, render: (row) =>
      h(NTag, { size: 'small', bordered: false,
        type: { pending: 'warning', resolved: 'success', ignored: 'default' }[row.status] },
        { default: () => ({ pending: '待处理', resolved: '已同步', ignored: '已忽略' }[row.status]) }) },
  { title: '操作', key: 'ops', width: 280, render: (row) => row.status !== 'pending' ? null
      : h('div', [
          h(NSpace, { size: 6 }, { default: () => [
            h(NButton, { size: 'small', type: 'primary', loading: acting.value === row.id,
              disabled: isApiRemoved(row), onClick: () => aiSync(row) }, { default: () => 'AI 同步' }),
            h(NButton, { size: 'small', loading: acting.value === row.id,
              onClick: () => ack(row) }, { default: () => '确认无需修改' }),
            h(NButton, { size: 'small', loading: acting.value === row.id,
              onClick: () => ignore(row) }, { default: () => '忽略' }),
          ] }),
          isApiRemoved(row) ? h('div', { class: 'err-text' }, '接口已删除，等人工处理') : null,
        ]) },
]
const rowProps = (row) => ({ style: 'cursor:pointer', onClick: () => open(row) })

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
