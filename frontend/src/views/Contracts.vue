<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <div style="margin-bottom:12px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
      <el-button type="primary" :loading="syncing" @click="sync">同步 Apifox</el-button>
      <el-button :loading="detecting" @click="detect">本地变更检测</el-button>
      <el-button @click="openConfig">Apifox 服务配置</el-button>
      <span style="color:#909399">{{ serviceNames.length ? `已配置：${serviceNames.join('、')}` : '未配置 Apifox 服务' }}</span>
      <el-tag v-if="pendingImpacts.length" type="warning">待处理影响 {{ pendingImpacts.length }}</el-tag>
    </div>
    <el-alert v-if="warning" :title="warning" type="warning" show-icon style="margin-bottom:12px" />

    <el-card v-if="lastChanges.length" shadow="never" style="margin-bottom:12px">
      <template #header><strong>最近同步变更清单</strong></template>
      <p v-for="(t, i) in lastChanges" :key="i" style="margin:4px 0">
        <el-tag size="small" :type="t.includes('删除接口') ? 'danger' : 'info'">{{ t }}</el-tag>
      </p>
    </el-card>

    <el-card shadow="never" style="margin-bottom:12px">
      <template #header>
        <strong>变更影响清单</strong>
        <el-radio-group v-model="impactFilter" size="small" style="margin-left:12px" @change="loadImpacts">
          <el-radio-button value="pending">待处理</el-radio-button>
          <el-radio-button value="">全部</el-radio-button>
        </el-radio-group>
      </template>
      <el-empty v-if="!impacts.length" description="暂无影响项" :image-size="60" />
      <el-table v-else :data="impacts" size="small">
        <el-table-column label="来源" width="200">
          <template #default="{ row }">
            {{ { contract: '契约变更', functional_case: '功能用例变更', reference: '引用文件变更' }[row.source_type] || row.source_type }}
            <div style="color:#909399">{{ row.source_id }}</div>
          </template>
        </el-table-column>
        <el-table-column label="受影响" width="110">
          <template #default="{ row }">{{ row.affected_asset_id }}</template>
        </el-table-column>
        <el-table-column label="变更说明">
          <template #default="{ row }">
            <el-tag v-if="row.is_breaking" size="small" type="danger" style="margin-right:6px">破坏性</el-tag>
            {{ row.summary }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="{ pending: 'warning', resolved: 'success', ignored: 'info' }[row.status]">
              {{ { pending: '待处理', resolved: '已同步', ignored: '已忽略' }[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280">
          <template #default="{ row }">
            <template v-if="row.status === 'pending'">
              <el-button size="small" type="primary" :loading="acting === row.id"
                :disabled="isApiRemoved(row)" @click="aiSync(row)">AI 同步</el-button>
              <el-button size="small" :loading="acting === row.id" @click="ack(row)">确认无需修改</el-button>
              <el-button size="small" :loading="acting === row.id" @click="ignore(row)">忽略</el-button>
              <div v-if="isApiRemoved(row)" style="color:#f56c6c">接口已删除，等人工处理</div>
            </template>
          </template>
        </el-table-column>
      </el-table>
      <DraftCard v-if="syncDraftId" :draft-id="syncDraftId" :refresh-key="draftKey" @changed="onDraftChanged" />
    </el-card>

    <el-table :data="rows" @row-click="open" style="cursor:pointer">
      <el-table-column prop="service" label="服务" width="160" />
      <el-table-column prop="method" label="方法" width="90" />
      <el-table-column prop="path" label="路径" />
      <el-table-column prop="summary" label="说明" />
    </el-table>
    <el-drawer v-model="show" :title="detail?.api_key" size="55%">
      <template v-if="detail">
        <template v-for="sec in sections" :key="sec.key">
          <h4>{{ sec.label }}</h4>
          <el-table :data="detail[sec.key]" size="small">
            <el-table-column prop="path" label="字段" />
            <el-table-column prop="type" label="类型" width="90" />
            <el-table-column label="必填" width="70"><template #default="{ row }">{{ row.required ? '是' : '' }}</template></el-table-column>
            <el-table-column prop="description" label="说明" />
          </el-table>
        </template>
      </template>
    </el-drawer>

    <el-dialog v-model="showConfig" title="Apifox 服务配置" width="720px">
      <el-alert v-if="warning" :title="warning" type="warning" show-icon style="margin-bottom:12px" />
      <div v-for="(row, i) in configRows" :key="i"
        style="display:flex;gap:8px;margin-bottom:8px;align-items:center">
        <el-input v-model="row.name" placeholder="服务名，如 vonci" style="width:150px" />
        <el-input v-model="row.share_url" placeholder="Apifox 分享链接" style="flex:1" />
        <el-input v-model="row.password" type="password" show-password
          :placeholder="row.password_set ? '已设置（*** 保留原密码）' : '分享密码'" style="width:200px" />
        <el-tag v-if="row.password_set" size="small" :type="row.encrypted ? 'success' : 'warning'">
          {{ row.encrypted ? '已加密' : '明文' }}</el-tag>
        <el-button size="small" @click="configRows.splice(i, 1)">删除</el-button>
      </div>
      <el-button size="small" @click="configRows.push({ name: '', share_url: '', password: '' })">加一个服务</el-button>
      <template #footer>
        <el-button @click="showConfig = false">取消</el-button>
        <el-button type="primary" @click="saveConfig">保存</el-button>
      </template>
    </el-dialog>
  </template>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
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
const err = (e) => ElMessage.error(e.response?.data?.detail || e.message)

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
  ElMessage.success(`${label}完成：${changes.length} 项变更，${imps.length} 条受影响用例`)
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
    if (!r.results.length) ElMessage.info(r.message || '无变更')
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
    ElMessage.success(`已生成 ${row.affected_asset_id} 同步草案，采纳后影响关闭`)
  } catch (e) { err(e) }
  acting.value = null
}
async function ack(row) {
  acting.value = row.id
  try {
    await api.impactAck(props.pid, row.id)
    ElMessage.success(`${row.affected_asset_id} 已确认无需修改，covers 已刷齐`)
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
    ElMessage.success('Apifox 服务配置已保存（密码脱敏）')
  } catch (e) { err(e) }
}
onMounted(load)
</script>
