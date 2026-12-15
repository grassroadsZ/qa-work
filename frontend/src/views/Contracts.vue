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
      <UButton v-if="allImpacts.length" color="neutral" variant="link" size="sm"
               @click="toggleHistory">{{ showHistory ? '收起影响历史' : `影响历史（${allImpacts.length}）` }}</UButton>
    </div>
    <UAlert v-if="warning && !warningDismissed" color="warning" :title="warning"
            style="margin-bottom:24px" variant="subtle" close @update:open="dismissWarning" />

    <UCard v-if="lastChanges.length" class="mb-4">
      <template #header>
        <strong>最近同步变更清单</strong>
        <span class="ml-2 text-[13px] text-[#6e6e73]">同步后系统自动生成，无需填写</span>
      </template>
      <p v-for="(t, i) in lastChanges" :key="i" style="margin:4px 0">
        <UBadge size="sm" :color="t.includes('删除接口') ? 'error' : 'neutral'">{{ t }}</UBadge>
      </p>
    </UCard>

    <UCard v-if="pendingImpacts.length || showHistory" style="margin-bottom:24px;border-radius:16px">
      <template #header>
        <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
          <strong>变更影响清单</strong>
          <span class="text-[13px] text-[#6e6e73]">同步后系统自动生成，无需填写；逐条选 AI 同步、确认无需修改或忽略</span>
          <span class="flex-1" />
          <span class="text-[13px] text-[#6e6e73]">筛选</span>
          <div class="inline-flex rounded-[10px] bg-[#f5f5f7] p-1" role="tablist" aria-label="影响清单筛选">
            <button type="button" role="tab" :aria-selected="impactFilter === 'pending'"
                    class="rounded-[8px] px-3 py-1.5 text-[13px]"
                    :class="impactFilter === 'pending' ? 'bg-white font-semibold shadow-sm' : 'text-[#6e6e73]'"
                    @click="impactFilter = 'pending'">待处理 {{ pendingImpacts.length }}</button>
            <button type="button" role="tab" :aria-selected="impactFilter === ''"
                    class="rounded-[8px] px-3 py-1.5 text-[13px]"
                    :class="impactFilter === '' ? 'bg-white font-semibold shadow-sm' : 'text-[#6e6e73]'"
                    @click="impactFilter = ''">全部 {{ allImpacts.length }}</button>
          </div>
        </div>
      </template>
      <UEmpty v-if="!impacts.length"
              :title="impactFilter === 'pending' && allImpacts.length ? '没有待处理的影响项' : '暂无影响项'"
              description="同步 Apifox 后，接口变更影响到的用例会自动出现在这里。" />
      <div v-else class="overflow-x-auto"><UTable empty="暂无数据" :columns="impactColumns" :data="impacts" /></div>
      <DraftCard v-if="syncDraftId" :draft-id="syncDraftId" :refresh-key="draftKey" @changed="onDraftChanged" />
    </UCard>

    <div class="toolbar">
      <UInput v-model="keyword" placeholder="搜索接口：路径 / 说明 / 服务名" class="w-72" icon="i-lucide-search" />
      <span class="muted">{{ filteredRows.length }} / {{ rows.length }} 个接口</span>
    </div>
    <UEmpty v-if="!rows.length" title="接口库还是空的"
            description="先点上方「Apifox 服务配置」填分享链接，再点「同步 Apifox」拉取接口定义。" />
    <div v-else class="page-card overflow-x-auto">
      <UTable :columns="columns" :data="filteredRows" empty="没有匹配的接口，换个关键词试试" :ui="{ tr: 'cursor-pointer' }"
              @select="(e, row) => open(row.original)" />
    </div>
    <USlideover v-model:open="show" :title="detail?.api_key || ''" :ui="{ content: 'max-w-2xl' }">
      <template #body>
        <template v-if="detail">
          <template v-for="sec in sections" :key="sec.key">
            <h4>{{ sec.label }}</h4>
            <UTable empty="暂无数据" :columns="fieldColumns" :data="detail[sec.key]" />
          </template>
        </template>
      </template>
    </USlideover>

    <UModal v-model:open="showConfig" title="Apifox 服务配置"
            description="每个服务填分享链接与分享密码，同步时拉取接口定义到接口库。空行保存时自动忽略。"
            :ui="{ content: 'w-[720px]' }">
      <template #body>
      <p v-if="warning" class="mb-4 text-[13px] text-[#6e6e73]">{{ warning }}</p>
      <div class="flex flex-col gap-4">
        <section v-for="(row, i) in configRows" :key="i" data-testid="apifox-service-card"
                 class="rounded-2xl border border-[#e8e8ed] bg-white p-4">
          <div class="mb-3 flex items-center gap-2">
            <strong class="text-sm">服务 {{ i + 1 }}{{ row.name.trim() ? ` · ${row.name.trim()}` : '' }}</strong>
            <UBadge v-if="row.password_set" size="sm" :color="row.encrypted ? 'success' : 'warning'">
              {{ row.encrypted ? '密码已加密' : '密码明文' }}</UBadge>
            <span class="flex-1" />
            <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                     :aria-label="`删除服务 ${i + 1}`" @click="configRows.splice(i, 1)">删除</UButton>
          </div>
          <div class="grid gap-3 sm:grid-cols-2">
            <UFormField label="服务名">
              <UInput v-model="row.name" placeholder="如 vonci" class="w-full" />
            </UFormField>
            <UFormField label="分享链接" class="sm:col-span-2">
              <UInput v-model="row.share_url" placeholder="https://s.apifox.cn/…" class="w-full" />
            </UFormField>
            <UFormField label="分享密码">
              <UInput v-model="row.password" type="password" class="w-full"
                      :placeholder="row.password_set ? '已设置，留空或 *** 保留原密码' : 'Apifox 分享密码'" />
            </UFormField>
          </div>
        </section>
        <UButton color="neutral" variant="outline" icon="i-lucide-plus" class="self-start"
                 @click="configRows.push({ name: '', share_url: '', password: '' })">加一个服务</UButton>
      </div>
      </template>
      <template #footer>
        <div class="flex w-full items-center gap-2">
          <span class="text-xs text-[#6e6e73]">{{ filledCount }} 个服务将保存{{ emptyCount ? `，${emptyCount} 个空行忽略` : '' }}</span>
          <span class="flex-1" />
          <UButton color="neutral" variant="outline" @click="showConfig = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="savingConfig" @click="saveConfig">保存</UButton>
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
const keyword = ref('')
const filteredRows = computed(() => { const k = keyword.value.trim().toLowerCase(); return k ? rows.value.filter(r => JSON.stringify(r).toLowerCase().includes(k)) : rows.value })
const allImpacts = ref([]), impactFilter = ref('pending'), showHistory = ref(false)
function toggleHistory() {
  showHistory.value = !showHistory.value
  if (showHistory.value && !pendingImpacts.value.length) impactFilter.value = ''
}
const impacts = computed(() => impactFilter.value
  ? allImpacts.value.filter(i => i.status === impactFilter.value) : allImpacts.value)
const lastChanges = ref([]), warning = ref(''), serviceNames = ref([])
const warningDismissed = ref(localStorage.getItem('qa-secret-warning-dismissed') === '1')
function dismissWarning() {
  warningDismissed.value = true
  localStorage.setItem('qa-secret-warning-dismissed', '1')
}
const syncing = ref(false), detecting = ref(false), acting = ref(null)
const syncDraftId = ref(null), draftKey = ref(0)
const showConfig = ref(false), configRows = ref([]), savingConfig = ref(false)
const filledCount = computed(() => configRows.value.filter(r => r.name.trim()).length)
const emptyCount = computed(() => configRows.value.length - filledCount.value)
const sections = [
  { key: 'path_params', label: '路径参数' }, { key: 'query', label: 'Query 参数' },
  { key: 'headers', label: '请求头' }, { key: 'body_fields', label: '请求体字段' },
  { key: 'response_fields', label: '响应字段' },
]
const pendingImpacts = computed(() => allImpacts.value.filter(i => i.status === 'pending'))
const isApiRemoved = (row) => (row.detail?.changes || []).some(c => c.change_type === 'api_removed')
const err = (e) => message.error(errText(e))

const columns = [
  { accessorKey: 'service', header: '服务', size: 120,
    meta: { class: { th: 'w-[120px]', td: 'w-[120px] max-w-[120px] truncate' } },
    cell: ({ row }) => h('span', { title: row.original.service }, row.original.service) },
  { id: 'method', header: '方法', size: 88,
    meta: { class: { th: 'w-[88px]', td: 'w-[88px]' } },
    cell: ({ row }) =>
      badge(row.original.method === 'GET' ? 'info' : 'primary', row.original.method) },
  { accessorKey: 'path', header: '路径', size: 440,
    meta: { class: { th: 'w-[440px]', td: 'w-[440px] max-w-[440px]' } },
    cell: ({ row }) => h('span', { class: 'font-mono text-[13px] break-all', title: row.original.path }, row.original.path) },
  { accessorKey: 'summary', header: '说明',
    cell: ({ row }) => h('span', { class: 'block truncate', title: row.original.summary }, row.original.summary) },
]
const fieldColumns = [
  { accessorKey: 'path', header: '字段',
    cell: ({ row }) => h('span', { class: 'font-mono text-[13px] break-all', title: row.original.path }, row.original.path) },
  { accessorKey: 'type', header: '类型', size: 96, meta: { class: { th: 'w-24', td: 'w-24' } } },
  { id: 'required', header: '必填', size: 64, meta: { class: { th: 'w-16', td: 'w-16' } },
    cell: ({ row }) => row.original.required ? '是' : '' },
  { accessorKey: 'description', header: '说明',
    cell: ({ row }) => h('span', { class: 'block max-w-[320px] truncate', title: row.original.description }, row.original.description) },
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
  allImpacts.value = await api.impacts(props.pid, '')
}
async function open(row) { detail.value = await api.contractDetail(props.pid, row.api_key); show.value = true }

function showResult(r, label) {
  const changes = r.results.flatMap(x => x.change_texts || [])
  const imps = r.results.flatMap(x => x.impacts || [])
  lastChanges.value = changes
  const auto = r.auto_committed_files?.length
    ? `，已自动提交 ${r.auto_committed_files.length} 个未提交文件` : ''
  message.success(`${label}完成：${changes.length} 项变更，${imps.length} 条受影响用例${auto}`)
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
    if (!r.results.length) message.info((r.message || '无变更') + (r.auto_committed_files?.length ? `，已自动提交 ${r.auto_committed_files.length} 个文件` : ''))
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
  const bad = configRows.value.find(r => r.name.trim() && !r.share_url?.trim())
  if (bad) { message.error(`服务「${bad.name.trim()}」还没填分享链接，填好再保存`); return }
  const services = {}
  let ignored = 0
  for (const r of configRows.value) {
    if (r.name.trim()) services[r.name.trim()] = { share_url: r.share_url.trim(), password: r.password }
    else ignored++
  }
  savingConfig.value = true
  try {
    const cfg = await api.saveApifoxServices(props.pid, services)
    warning.value = cfg.warning || ''
    serviceNames.value = Object.keys(cfg.services)
    showConfig.value = false
    message.success(`Apifox 服务配置已保存：${Object.keys(services).length} 个服务${ignored ? `，忽略 ${ignored} 个空行` : ''}`)
  } catch (e) { err(e) }
  savingConfig.value = false
}
onMounted(load)
</script>
