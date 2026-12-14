<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <div style="margin-bottom:12px;display:flex;gap:8px;align-items:center">
      <span>执行环境</span>
      <el-select v-model="envId" placeholder="选择环境" style="width:240px">
        <el-option v-for="e in envs" :key="e.id" :label="e.name" :value="e.id" />
      </el-select>
      <el-button @click="$router.push('/environments')">管理环境</el-button>
      <span v-if="!envs.length" style="color:#e6a23c">还没有环境，先去环境页新建（指向 dev-mock 或测试环境）</span>
      <span style="flex:1" />
      <span>并发数</span>
      <el-input-number v-model="concurrency" :min="1" :max="20" size="small" style="width:110px" />
      <el-input v-model="batchTags" placeholder="标签筛选（逗号分隔）" size="small" style="width:180px" />
      <el-button type="success" :loading="batchRunning" @click="executeBatch">
        批量执行{{ selected.length ? `（已勾选 ${selected.length} 条）` : batchTags ? '（按标签）' : '（全部）' }}
      </el-button>
    </div>
    <el-card v-if="batch" shadow="never" style="margin-bottom:12px">
      <template #header>
        <strong>批次 #{{ batch.id }}</strong>
        <el-tag size="small" :type="batch.status === 'completed' ? (batch.failed_count ? 'danger' : 'success') : 'warning'" style="margin-left:8px">
          {{ batch.status === 'completed' ? '已完成' : '执行中' }}</el-tag>
        <span style="margin-left:12px">进度 {{ batch.finished_count }}/{{ batch.total_count }}
          · 通过 {{ batch.counts.passed }} · 失败 {{ batch.counts.failed + batch.counts.error }}
          · 跳过 {{ batch.counts.skipped }} · 并发 {{ batch.filter.concurrency }}</span>
        <el-progress :percentage="batch.progress_percent" style="margin-top:8px" />
      </template>
      <el-table :data="batch.executions" size="small" @row-click="(r) => $router.push(`/reports/${r.id}`)" style="cursor:pointer">
        <el-table-column prop="api_case_id" label="接口用例" width="120" />
        <el-table-column label="结果" width="110">
          <template #default="{ row }"><el-tag size="small" :type="tagType(row.status)">{{ label(row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="账号池账号" width="160">
          <template #default="{ row }">{{ Object.values(row.summary?.picked_accounts || {}).join(', ') || '-' }}</template>
        </el-table-column>
        <el-table-column label="断言" width="110">
          <template #default="{ row }">{{ row.summary?.passed_assertions ?? '-' }}/{{ row.summary?.total_assertions ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="说明"><template #default="{ row }">{{ row.summary?.message || '' }}</template></el-table-column>
      </el-table>
      <p v-if="batch.by_functional_case?.length" style="margin:10px 0 0;color:#606266">
        按功能用例汇总：
        <el-tag v-for="f in batch.by_functional_case" :key="f.fc_id" size="small" style="margin-right:6px"
          :type="f.status === 'passed' ? 'success' : f.status === 'failed' ? 'danger' : 'warning'">
          {{ f.fc_id }} 通过 {{ f.passed }}/{{ f.total }}</el-tag>
      </p>
    </el-card>
    <el-table :data="rows" @row-click="open" @selection-change="selected = $event" style="cursor:pointer">
      <el-table-column type="selection" width="45" />
      <el-table-column prop="id" label="编号" width="110" />
      <el-table-column prop="title" label="标题" />
      <el-table-column prop="version" label="版本" width="70" />
      <el-table-column prop="status" label="状态" width="100" />
      <el-table-column label="同步状态" width="150">
        <template #default="{ row }">
          <el-tag v-if="row.coverage_status === 'stale'" size="small" type="danger">已过期</el-tag>
          <el-tag v-else-if="row.coverage_status === 'uncovered'" size="small" type="info">未覆盖</el-tag>
          <el-tag v-else size="small" type="success">已同步</el-tag>
          <el-tag v-if="row.pending_impacts" size="small" type="warning" style="margin-left:4px">
            待同步 {{ row.pending_impacts }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="include" width="170">
        <template #default="{ row }">
          <span v-if="row.includes?.length">引用 {{ row.includes.join(', ') }}</span>
          <span v-if="row.included_by?.length" style="color:#909399"> 被 {{ row.included_by.join(', ') }} 引用</span>
        </template>
      </el-table-column>
      <el-table-column label="覆盖验证点">
        <template #default="{ row }">{{ (row.covers || []).map(c => c.point).join(', ') }}</template>
      </el-table-column>
      <el-table-column label="步骤数" width="80">
        <template #default="{ row }">{{ (row.setup || []).length + (row.steps || []).length }}</template>
      </el-table-column>
      <el-table-column label="最近执行" width="150">
        <template #default="{ row }">
          <el-tag v-if="lastExec[row.id]" size="small" :type="tagType(lastExec[row.id].status)"
            @click.stop="$router.push(`/reports/${lastExec[row.id].id}`)">
            #{{ lastExec[row.id].id }} {{ label(lastExec[row.id].status) }}</el-tag>
          <span v-else style="color:#909399">未执行</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" type="primary" :loading="running === row.id"
            @click.stop="execute(row)">执行</el-button>
          <el-button size="small" @click.stop="toChat(row)">对话调整</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-drawer v-model="show" :title="detail?.id + ' ' + detail?.title" size="55%">
      <template v-if="detail">
        <h4>执行历史</h4>
        <el-table :data="history" size="small" @row-click="(r) => $router.push(`/reports/${r.id}`)"
          style="cursor:pointer;margin-bottom:16px">
          <el-table-column prop="id" label="#" width="60" />
          <el-table-column label="结果" width="100">
            <template #default="{ row }"><el-tag size="small" :type="tagType(row.status)">{{ label(row.status) }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="started_at" label="开始时间" />
          <el-table-column label="断言" width="110">
            <template #default="{ row }">{{ row.summary?.passed_assertions }}/{{ row.summary?.total_assertions }}</template>
          </el-table-column>
        </el-table>
        <pre style="white-space:pre-wrap">{{ detail.raw_yaml }}</pre>
      </template>
    </el-drawer>
  </template>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../api'
const props = defineProps({ pid: Number })
const router = useRouter()
const rows = ref([]), detail = ref(null), show = ref(false)
const envs = ref([]), envId = ref(null), running = ref(null)
const lastExec = ref({}), history = ref([])
const selected = ref([]), concurrency = ref(2), batchTags = ref('')
const batch = ref(null), batchRunning = ref(false)
let batchTimer = null
const label = (s) => ({ passed: '通过', failed: '失败', error: '错误', skipped: '跳过' }[s] || s)
const tagType = (s) => ({ passed: 'success', failed: 'danger', error: 'danger', skipped: 'info' }[s] || 'info')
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
  if (!envId.value) { ElMessage.warning('先选择执行环境'); return }
  localStorage.setItem(`env-${props.pid}`, envId.value)
  running.value = row.id
  try {
    const r = await api.execute(props.pid, { api_case_id: row.id, environment_id: envId.value })
    ElMessage[r.status === 'passed' ? 'success' : 'warning'](
      `${row.id} 执行${label(r.status)}（#${r.id}）`)
    router.push(`/reports/${r.id}`)
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  running.value = null
}
function toChat(row) {
  router.push({ path: '/chat', query: { prefill: `调整接口用例 ${row.id}《${row.title}》：` } })
}
async function executeBatch() {
  if (!envId.value) { ElMessage.warning('先选择执行环境'); return }
  localStorage.setItem(`env-${props.pid}`, envId.value)
  batchRunning.value = true
  try {
    batch.value = await api.createBatch(props.pid, {
      environment_id: envId.value, concurrency: concurrency.value,
      ac_ids: selected.value.map(r => r.id),
      tags: selected.value.length ? [] : batchTags.value.split(/[,，]/).map(x => x.trim()).filter(Boolean),
    })
    ElMessage.success(`批次 #${batch.value.id} 已创建，共 ${batch.value.total_count} 条，并发 ${concurrency.value}`)
    clearInterval(batchTimer)
    batchTimer = setInterval(async () => {
      batch.value = await api.batch(props.pid, batch.value.id)
      if (batch.value.status === 'completed') {
        clearInterval(batchTimer); batchRunning.value = false; load()
        ElMessage[batch.value.failed_count ? 'warning' : 'success'](
          `批次 #${batch.value.id} 完成：通过 ${batch.value.passed_count}/${batch.value.total_count}`)
      }
    }, 1000)
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message); batchRunning.value = false }
}
onMounted(load)
</script>
