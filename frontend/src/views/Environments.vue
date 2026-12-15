<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <UButton color="primary" variant="solid" @click="openCreate">新建环境</UButton>
      <span class="muted">密钥脱敏显示（***）；编辑时保留 *** 表示不改原值。密码建议用 ${ENV_XXX} 环境变量引用。</span>
    </div>
    <div class="page-card overflow-x-auto"><UTable empty="暂无数据" :columns="envColumns" :data="rows" /></div>

    <h3 style="margin:26px 0 10px">定时回归（cron 或间隔秒，后台调度触发批次；失败发环境 Webhook）</h3>
    <div class="toolbar">
      <UButton color="primary" variant="solid" @click="openSchedule">新建定时任务</UButton>
      <span class="muted">CI 触发：POST /api/projects/{pid}/execution-batches
        带 trigger_type=ci 与 callback_url，完成后回调结果摘要</span>
    </div>
    <div class="page-card overflow-x-auto"><UTable empty="暂无数据" :columns="schedColumns" :data="schedules" /></div>

    <UModal v-model:open="showSchedule" title="新建定时回归" :ui="{ content: 'max-w-lg' }">
      <template #body>
      <div class="flex flex-col gap-3">
        <UFormField label="名称"><UInput class="w-full" v-model="schedForm.name" /></UFormField>
        <UFormField label="环境">
          <USelect class="w-full" v-model="schedForm.environment_id" :items="envOptions" />
        </UFormField>
        <UFormField label="计划类型">
          <URadioGroup v-model="schedForm.mode" orientation="horizontal"
                       :items="[{ label: 'cron 表达式', value: 'cron' }, { label: '间隔秒数', value: 'interval' }]" />
        </UFormField>
        <UFormField v-if="schedForm.mode === 'cron'" label="cron">
          <UInput class="w-full" v-model="schedForm.cron_expr" placeholder="0 2 * * *（每天凌晨2点，分 时 日 月 周）" />
        </UFormField>
        <UFormField v-else label="间隔（秒）">
          <UInputNumber v-model="schedForm.interval_seconds" :min="3" />
        </UFormField>
        <UFormField label="标签筛选">
          <UInput class="w-full" v-model="schedForm.tags" placeholder="逗号分隔，如 回归集；留空跑全部" />
        </UFormField>
        <UFormField label="并发数">
          <UInputNumber v-model="schedForm.concurrency" :min="1" :max="20" />
        </UFormField>
      </div>
      </template>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <UButton color="neutral" variant="outline" @click="showSchedule = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="busy" @click="saveSchedule">创建</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="show" :title="form.id ? '编辑环境' : '新建环境'" :ui="{ content: 'max-w-2xl' }">
      <template #body>
      <div class="flex flex-col gap-3">
        <UFormField label="名称"><UInput class="w-full" v-model="form.name" placeholder="如 dev-mock 本地" /></UFormField>
        <UFormField label="服务地址映射（base_urls）">
          <UTextarea class="w-full" v-model="form.base_urls" :rows="2" placeholder='{"vonci": "http://127.0.0.1:9001"}' />
        </UFormField>
        <UFormField label="公共 headers">
          <UTextarea class="w-full" v-model="form.headers" :rows="2" placeholder='{"X-Channel": "PC"}' />
        </UFormField>
        <UFormField label="自动登录（login_config）">
          <UTextarea class="w-full" v-model="form.login_config" :rows="5" placeholder='{"api":"vonci POST /api/login","params":{"cust_id":"100001","password":"${ENV_LOGIN_PASSWORD}"},"token_path":"data.token","header_name":"Authorization","header_prefix":"Bearer "}' />
        </UFormField>
        <UFormField label="数据库只读连接（db_config，DB 断言用）">
          <UTextarea class="w-full" v-model="form.db_config" :rows="2" placeholder='{"type":"sqlite","path":"/abs/path/mock.db"} 或 {"url":"sqlite:////abs/path/mock.db"}' />
        </UFormField>
        <UFormField label="账号池（account_pool）">
          <UTextarea class="w-full" v-model="form.account_pool" :rows="2" placeholder='{"funded": ["100001", "100002"]}' />
        </UFormField>
        <UFormField label="失败通知 Webhook（webhook_url）">
          <UInput class="w-full" v-model="form.webhook_url" placeholder="失败通知：企微 qyapi.weixin.qq.com / 飞书 open.feishu.cn 自动区分格式，只发摘要" />
        </UFormField>
      </div>
      </template>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <UButton color="neutral" variant="outline" @click="fillMock">填 dev-mock 示例</UButton>
          <UButton color="primary" variant="solid" :loading="busy" @click="save">保存</UButton>
        </div>
      </template>
    </UModal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { btn, space } from '../render'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
const props = defineProps({ pid: Number })
const rows = ref([]), show = ref(false), busy = ref(false)
const schedules = ref([]), showSchedule = ref(false), schedForm = ref({})
const form = ref({})
const envOptions = computed(() => rows.value.map(e => ({ label: e.name, value: e.id })))
const envColumns = [
  { accessorKey: 'id', header: 'ID' },
  { accessorKey: 'name', header: '名称' },
  { id: 'base_urls', header: '服务映射 base_urls',
    cell: ({ row }) => Object.entries(row.original.base_urls || {}).map(([k, v]) => `${k} → ${v}`).join('，') },
  { id: 'login', header: '自动登录', cell: ({ row }) => row.original.login_config?.api || '未配置' },
  { id: 'pool', header: '账号池',
    cell: ({ row }) => Object.entries(row.original.account_pool || {}).map(([k, v]) => `${k}(${v.length})`).join('，') || '无' },
  { id: 'ops', header: '操作', cell: ({ row }) => space([
      btn('编辑', { onClick: () => openEdit(row.original) }),
      btn('删除', { color: 'error', variant: 'soft', onClick: () => remove(row.original) }) ]) },
]
const schedColumns = [
  { accessorKey: 'id', header: 'ID' },
  { accessorKey: 'name', header: '名称' },
  { id: 'plan', header: '计划', cell: ({ row }) => row.original.cron_expr || ('每 ' + row.original.interval_seconds + ' 秒') },
  { id: 'filter', header: '筛选', cell: ({ row }) =>
      `${[row.original.tags?.join(','), row.original.ac_ids?.join(','), row.original.fc_ids?.join(',')].filter(Boolean).join(' / ') || '全部用例'} · 并发 ${row.original.concurrency}` },
  { id: 'next', header: '下次运行', cell: ({ row }) => row.original.enabled ? row.original.next_run_at : '已停用' },
  { id: 'last', header: '上次批次', cell: ({ row }) => row.original.last_batch_id ? '#' + row.original.last_batch_id : '-' },
  { id: 'ops', header: '操作', cell: ({ row }) => space([
      btn('立即运行', { onClick: () => runNow(row.original) }),
      btn(row.original.enabled ? '停用' : '启用', { onClick: () => toggleSchedule(row.original) }),
      btn('删除', { color: 'error', variant: 'soft', onClick: () => removeSchedule(row.original) }) ]) },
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
      params: { cust_id: '100001', password: '123456' },
      token_path: 'data.token', header_name: 'Authorization', header_prefix: 'Bearer ' }, null, 2),
    db_config: JSON.stringify({ type: 'sqlite', path: 'dev-mock/mock.db' }, null, 2),
    account_pool: '{\n  "funded": ["100001", "100002"]\n}' }
  message.info('已填 dev-mock 示例（本地模拟服务，登录密码 123456），保存后即可执行')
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
