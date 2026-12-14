<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <div style="margin-bottom:12px;display:flex;gap:8px;align-items:center">
      <el-button type="primary" @click="openCreate">新建环境</el-button>
      <span style="color:#909399">密钥脱敏显示（***）；编辑时保留 *** 表示不改原值。密码建议用 ${ENV_XXX} 环境变量引用。</span>
    </div>
    <el-table :data="rows">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" width="160" />
      <el-table-column label="服务映射 base_urls">
        <template #default="{ row }">{{ Object.entries(row.base_urls || {}).map(([k, v]) => `${k} → ${v}`).join('，') }}</template>
      </el-table-column>
      <el-table-column label="自动登录" width="220">
        <template #default="{ row }">{{ row.login_config?.api || '未配置' }}</template>
      </el-table-column>
      <el-table-column label="账号池" width="180">
        <template #default="{ row }">{{ Object.entries(row.account_pool || {}).map(([k, v]) => `${k}(${v.length})`).join('，') || '无' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <h3 style="margin:24px 0 8px">定时回归（cron 或间隔秒，后台调度触发批次；失败发环境 Webhook）</h3>
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
      <el-button type="primary" @click="openSchedule">新建定时任务</el-button>
      <span style="color:#909399">CI 触发：POST /api/projects/{pid}/execution-batches
        带 trigger_type=ci 与 callback_url，完成后回调结果摘要</span>
    </div>
    <el-table :data="schedules">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" width="160" />
      <el-table-column label="计划" width="200">
        <template #default="{ row }">{{ row.cron_expr || ('每 ' + row.interval_seconds + ' 秒') }}</template>
      </el-table-column>
      <el-table-column label="筛选" width="220">
        <template #default="{ row }">
          {{ [row.tags?.join(','), row.ac_ids?.join(','), row.fc_ids?.join(',')].filter(Boolean).join(' / ') || '全部用例' }}
          · 并发 {{ row.concurrency }}</template>
      </el-table-column>
      <el-table-column label="下次运行" width="200">
        <template #default="{ row }">{{ row.enabled ? row.next_run_at : '已停用' }}</template>
      </el-table-column>
      <el-table-column label="上次批次" width="110">
        <template #default="{ row }">{{ row.last_batch_id ? '#' + row.last_batch_id : '-' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" @click="runNow(row)">立即运行</el-button>
          <el-button size="small" @click="toggleSchedule(row)">{{ row.enabled ? '停用' : '启用' }}</el-button>
          <el-button size="small" type="danger" @click="removeSchedule(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showSchedule" title="新建定时回归" width="560px">
      <el-form label-width="120px">
        <el-form-item label="名称"><el-input v-model="schedForm.name" /></el-form-item>
        <el-form-item label="环境">
          <el-select v-model="schedForm.environment_id" style="width:100%">
            <el-option v-for="e in rows" :key="e.id" :label="e.name" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="计划类型">
          <el-radio-group v-model="schedForm.mode">
            <el-radio value="cron">cron 表达式</el-radio>
            <el-radio value="interval">间隔秒数</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="schedForm.mode === 'cron'" label="cron">
          <el-input v-model="schedForm.cron_expr" placeholder="0 2 * * *（每天凌晨2点，分 时 日 月 周）" />
        </el-form-item>
        <el-form-item v-else label="间隔（秒）">
          <el-input-number v-model="schedForm.interval_seconds" :min="3" />
        </el-form-item>
        <el-form-item label="标签筛选">
          <el-input v-model="schedForm.tags" placeholder="逗号分隔，如 回归集；留空跑全部" />
        </el-form-item>
        <el-form-item label="并发数">
          <el-input-number v-model="schedForm.concurrency" :min="1" :max="20" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="busy" @click="saveSchedule">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="show" :title="form.id ? '编辑环境' : '新建环境'" width="680px">
      <el-form label-width="130px">
        <el-form-item label="名称"><el-input v-model="form.name" placeholder="如 dev-mock 本地" /></el-form-item>
        <el-form-item label="base_urls">
          <el-input v-model="form.base_urls" type="textarea" :rows="2"
            placeholder='{"vonci": "http://127.0.0.1:9001"}' />
        </el-form-item>
        <el-form-item label="公共 headers">
          <el-input v-model="form.headers" type="textarea" :rows="2" placeholder='{"X-Channel": "PC"}' />
        </el-form-item>
        <el-form-item label="login_config">
          <el-input v-model="form.login_config" type="textarea" :rows="5"
            placeholder='{"api":"vonci POST /api/login","params":{"cust_id":"100001","password":"${ENV_LOGIN_PASSWORD}"},"token_path":"data.token","header_name":"Authorization","header_prefix":"Bearer "}' />
        </el-form-item>
        <el-form-item label="db_config（只读）">
          <el-input v-model="form.db_config" type="textarea" :rows="2"
            placeholder='{"type":"sqlite","path":"/abs/path/mock.db"} 或 {"url":"sqlite:////abs/path/mock.db"}' />
        </el-form-item>
        <el-form-item label="account_pool">
          <el-input v-model="form.account_pool" type="textarea" :rows="2"
            placeholder='{"funded": ["100001", "100002"]}' />
        </el-form-item>
        <el-form-item label="webhook_url">
          <el-input v-model="form.webhook_url"
                    placeholder="失败通知：企微 qyapi.weixin.qq.com / 飞书 open.feishu.cn 自动区分格式，只发摘要" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="fillMock">填 dev-mock 示例</el-button>
        <el-button type="primary" :loading="busy" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </template>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
const props = defineProps({ pid: Number })
const rows = ref([]), show = ref(false), busy = ref(false)
const schedules = ref([]), showSchedule = ref(false), schedForm = ref({})
const form = ref({})
async function load() {
  if (!props.pid) return
  rows.value = await api.environments(props.pid)
  schedules.value = await api.schedules(props.pid)
}
function openSchedule() {
  schedForm.value = { name: '定时回归', environment_id: rows.value[0]?.id, mode: 'cron',
    cron_expr: '0 2 * * *', interval_seconds: 3600, tags: '', concurrency: 2 }
  showSchedule.value = true
}
async function saveSchedule() {
  busy.value = true
  try {
    const f = schedForm.value
    await api.createSchedule(props.pid, {
      name: f.name, environment_id: f.environment_id,
      cron_expr: f.mode === 'cron' ? f.cron_expr : null,
      interval_seconds: f.mode === 'interval' ? f.interval_seconds : null,
      tags: f.tags.split(/[,，]/).map(x => x.trim()).filter(Boolean),
      concurrency: f.concurrency })
    showSchedule.value = false; ElMessage.success('定时任务已创建'); await load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  busy.value = false
}
async function runNow(row) {
  const b = await api.runScheduleNow(props.pid, row.id)
  ElMessage.success(`批次 #${b.id} 已触发（${b.total_count} 条）`); await load()
}
async function toggleSchedule(row) {
  await api.updateSchedule(props.pid, row.id, { enabled: !row.enabled }); await load()
}
async function removeSchedule(row) {
  await ElMessageBox.confirm(`删除定时任务「${row.name}」？`, '确认', { type: 'warning' })
  await api.deleteSchedule(props.pid, row.id); await load()
}
function openCreate() {
  form.value = { name: '', base_urls: '{\n  "vonci": "http://127.0.0.1:9001"\n}', headers: '{}',
    login_config: '', db_config: '', account_pool: '{\n  "funded": ["100001", "100002"]\n}', webhook_url: '' }
  show.value = true
}
function openEdit(row) {
  const j = (v) => v ? JSON.stringify(v, null, 2) : ''
  form.value = { id: row.id, name: row.name, base_urls: j(row.base_urls), headers: j(row.headers),
    login_config: j(row.login_config), db_config: j(row.db_config),
    account_pool: j(row.account_pool), webhook_url: row.webhook_url || '' }
  show.value = true
}
function fillMock() {
  form.value = { ...form.value, name: form.value.name || 'dev-mock 本地',
    base_urls: '{\n  "vonci": "http://127.0.0.1:9001"\n}',
    login_config: JSON.stringify({ api: 'vonci POST /api/login',
      params: { cust_id: '100001', password: '${ENV_LOGIN_PASSWORD}' },
      token_path: 'data.token', header_name: 'Authorization', header_prefix: 'Bearer ' }, null, 2),
    account_pool: '{\n  "funded": ["100001", "100002"]\n}' }
  ElMessage.info('已填示例；db_config 的 mock.db 绝对路径需按本机修改，登录密码走环境变量 ENV_LOGIN_PASSWORD')
}
function parse(label, text, fallback) {
  if (!text?.trim()) return fallback
  try { return JSON.parse(text) } catch (e) { throw new Error(`${label} 不是合法 JSON: ${e.message}`) }
}
async function save() {
  busy.value = true
  try {
    const body = { name: form.value.name,
      base_urls: parse('base_urls', form.value.base_urls, {}),
      headers: parse('headers', form.value.headers, {}),
      login_config: parse('login_config', form.value.login_config, null),
      db_config: parse('db_config', form.value.db_config, null),
      account_pool: parse('account_pool', form.value.account_pool, {}),
      webhook_url: form.value.webhook_url || null }
    if (form.value.id) await api.updateEnvironment(props.pid, form.value.id, body)
    else await api.createEnvironment(props.pid, body)
    show.value = false; ElMessage.success('环境已保存'); await load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  busy.value = false
}
async function remove(row) {
  await ElMessageBox.confirm(`删除环境「${row.name}」？`, '确认', { type: 'warning' })
  await api.deleteEnvironment(props.pid, row.id); await load()
}
onMounted(load)
</script>
