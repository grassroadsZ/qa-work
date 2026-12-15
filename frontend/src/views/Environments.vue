<template>
  <n-alert v-if="!pid" type="info" title="请先选择或新建项目" />
  <template v-else>
    <div class="toolbar">
      <n-button type="primary" @click="openCreate">新建环境</n-button>
      <span class="muted">密钥脱敏显示（***）；编辑时保留 *** 表示不改原值。密码建议用 ${ENV_XXX} 环境变量引用。</span>
    </div>
    <n-data-table :columns="envColumns" :data="rows" :row-key="r => r.id"
                  :bordered="false" class="page-card" :scroll-x="900" />

    <h3 style="margin:26px 0 10px">定时回归（cron 或间隔秒，后台调度触发批次；失败发环境 Webhook）</h3>
    <div class="toolbar">
      <n-button type="primary" @click="openSchedule">新建定时任务</n-button>
      <span class="muted">CI 触发：POST /api/projects/{pid}/execution-batches
        带 trigger_type=ci 与 callback_url，完成后回调结果摘要</span>
    </div>
    <n-data-table :columns="schedColumns" :data="schedules" :row-key="r => r.id"
                  :bordered="false" class="page-card" :scroll-x="980" />

    <n-modal v-model:show="showSchedule" preset="card" title="新建定时回归"
             style="width:min(560px,94vw)">
      <n-form label-placement="left" label-width="120">
        <n-form-item label="名称"><n-input v-model:value="schedForm.name" /></n-form-item>
        <n-form-item label="环境">
          <n-select v-model:value="schedForm.environment_id" :options="envOptions" />
        </n-form-item>
        <n-form-item label="计划类型">
          <n-radio-group v-model:value="schedForm.mode">
            <n-radio value="cron">cron 表达式</n-radio>
            <n-radio value="interval">间隔秒数</n-radio>
          </n-radio-group>
        </n-form-item>
        <n-form-item v-if="schedForm.mode === 'cron'" label="cron">
          <n-input v-model:value="schedForm.cron_expr" placeholder="0 2 * * *（每天凌晨2点，分 时 日 月 周）" />
        </n-form-item>
        <n-form-item v-else label="间隔（秒）">
          <n-input-number v-model:value="schedForm.interval_seconds" :min="3" />
        </n-form-item>
        <n-form-item label="标签筛选">
          <n-input v-model:value="schedForm.tags" placeholder="逗号分隔，如 回归集；留空跑全部" />
        </n-form-item>
        <n-form-item label="并发数">
          <n-input-number v-model:value="schedForm.concurrency" :min="1" :max="20" />
        </n-form-item>
      </n-form>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <n-button @click="showSchedule = false">取消</n-button>
          <n-button type="primary" :loading="busy" @click="saveSchedule">创建</n-button>
        </div>
      </template>
    </n-modal>

    <n-modal v-model:show="show" preset="card" :title="form.id ? '编辑环境' : '新建环境'"
             style="width:min(680px,94vw)">
      <n-form label-placement="left" label-width="130">
        <n-form-item label="名称"><n-input v-model:value="form.name" placeholder="如 dev-mock 本地" /></n-form-item>
        <n-form-item label="base_urls">
          <n-input v-model:value="form.base_urls" type="textarea" :rows="2"
                   placeholder='{"vonci": "http://127.0.0.1:9001"}' />
        </n-form-item>
        <n-form-item label="公共 headers">
          <n-input v-model:value="form.headers" type="textarea" :rows="2" placeholder='{"X-Channel": "PC"}' />
        </n-form-item>
        <n-form-item label="login_config">
          <n-input v-model:value="form.login_config" type="textarea" :rows="5"
                   placeholder='{"api":"vonci POST /api/login","params":{"cust_id":"100001","password":"${ENV_LOGIN_PASSWORD}"},"token_path":"data.token","header_name":"Authorization","header_prefix":"Bearer "}' />
        </n-form-item>
        <n-form-item label="db_config（只读）">
          <n-input v-model:value="form.db_config" type="textarea" :rows="2"
                   placeholder='{"type":"sqlite","path":"/abs/path/mock.db"} 或 {"url":"sqlite:////abs/path/mock.db"}' />
        </n-form-item>
        <n-form-item label="account_pool">
          <n-input v-model:value="form.account_pool" type="textarea" :rows="2"
                   placeholder='{"funded": ["100001", "100002"]}' />
        </n-form-item>
        <n-form-item label="webhook_url">
          <n-input v-model:value="form.webhook_url"
                   placeholder="失败通知：企微 qyapi.weixin.qq.com / 飞书 open.feishu.cn 自动区分格式，只发摘要" />
        </n-form-item>
      </n-form>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <n-button @click="fillMock">填 dev-mock 示例</n-button>
          <n-button type="primary" :loading="busy" @click="save">保存</n-button>
        </div>
      </template>
    </n-modal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { NAlert, NButton, NDataTable, NModal, NForm, NFormItem, NInput, NSelect,
         NRadioGroup, NRadio, NInputNumber, NSpace } from 'naive-ui'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
const props = defineProps({ pid: Number })
const rows = ref([]), show = ref(false), busy = ref(false)
const schedules = ref([]), showSchedule = ref(false), schedForm = ref({})
const form = ref({})
const envOptions = computed(() => rows.value.map(e => ({ label: e.name, value: e.id })))
const btn = (label, onClick, type) => h(NButton, { size: 'small', type, onClick },
  { default: () => label })
const envColumns = [
  { title: 'ID', key: 'id', width: 60 },
  { title: '名称', key: 'name', width: 160 },
  { title: '服务映射 base_urls', key: 'base_urls',
    render: (row) => Object.entries(row.base_urls || {}).map(([k, v]) => `${k} → ${v}`).join('，') },
  { title: '自动登录', key: 'login', width: 220, render: (row) => row.login_config?.api || '未配置' },
  { title: '账号池', key: 'pool', width: 180,
    render: (row) => Object.entries(row.account_pool || {}).map(([k, v]) => `${k}(${v.length})`).join('，') || '无' },
  { title: '操作', key: 'ops', width: 160, render: (row) => h(NSpace, { size: 6 }, { default: () => [
      btn('编辑', () => openEdit(row)), btn('删除', () => remove(row), 'error') ] }) },
]
const schedColumns = [
  { title: 'ID', key: 'id', width: 60 },
  { title: '名称', key: 'name', width: 160 },
  { title: '计划', key: 'plan', width: 200,
    render: (row) => row.cron_expr || ('每 ' + row.interval_seconds + ' 秒') },
  { title: '筛选', key: 'filter', width: 220, render: (row) =>
      `${[row.tags?.join(','), row.ac_ids?.join(','), row.fc_ids?.join(',')].filter(Boolean).join(' / ') || '全部用例'} · 并发 ${row.concurrency}` },
  { title: '下次运行', key: 'next', width: 200,
    render: (row) => row.enabled ? row.next_run_at : '已停用' },
  { title: '上次批次', key: 'last', width: 110,
    render: (row) => row.last_batch_id ? '#' + row.last_batch_id : '-' },
  { title: '操作', key: 'ops', width: 240, render: (row) => h(NSpace, { size: 6 }, { default: () => [
      btn('立即运行', () => runNow(row)),
      btn(row.enabled ? '停用' : '启用', () => toggleSchedule(row)),
      btn('删除', () => removeSchedule(row), 'error') ] }) },
]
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
    showSchedule.value = false; message.success('定时任务已创建'); await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function runNow(row) {
  const b = await api.runScheduleNow(props.pid, row.id)
  message.success(`批次 #${b.id} 已触发（${b.total_count} 条）`); await load()
}
async function toggleSchedule(row) {
  await api.updateSchedule(props.pid, row.id, { enabled: !row.enabled }); await load()
}
async function removeSchedule(row) {
  try { await confirm(`删除定时任务「${row.name}」？`) } catch { return }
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
  message.info('已填示例；db_config 的 mock.db 绝对路径需按本机修改，登录密码走环境变量 ENV_LOGIN_PASSWORD')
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
    show.value = false; message.success('环境已保存'); await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function remove(row) {
  try { await confirm(`删除环境「${row.name}」？`) } catch { return }
  await api.deleteEnvironment(props.pid, row.id); await load()
}
onMounted(load)
</script>
