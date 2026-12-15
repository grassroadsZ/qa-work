<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <UButton color="primary" variant="solid" @click="openCreate">新建环境</UButton>
      <span class="muted">被测系统的一套地址与账号配置：服务地址、自动登录、数据库（DB 断言用）、账号池。密码加密存储、回显掩码。</span>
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

    <UModal v-model:open="show" :title="form.id ? '编辑环境' : '新建环境'" :ui="{ content: 'max-w-3xl' }">
      <template #body>
      <div class="flex flex-col gap-5">
        <UFormField label="环境名称" hint="如 测试环境 / 预发">
          <UInput class="w-full" v-model="form.name" placeholder="如 vonci 测试环境" />
        </UFormField>

        <section>
          <div class="sec-title">服务地址</div>
          <p class="muted sec-hint">每个服务在该环境下的访问地址，接口用例按服务名找地址。</p>
          <div v-for="(r, i) in form.baseRows" :key="i" class="row-line">
            <UInputMenu v-model="r.service" :items="serviceOptions" create-item class="w-44"
                        placeholder="服务名，如 vonci" />
            <UInput v-model="r.url" class="flex-1" placeholder="http://10.0.0.5:8080 或 https://test.example.com" />
            <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                     :disabled="form.baseRows.length <= 1" @click="form.baseRows.splice(i, 1)" />
          </div>
          <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                   @click="form.baseRows.push({ service: '', url: '' })">加一个服务</UButton>
        </section>

        <section>
          <div class="sec-title">公共请求头</div>
          <p class="muted sec-hint">每个请求都带上的 header，如渠道标识。没有可留空。</p>
          <div v-for="(r, i) in form.headerRows" :key="i" class="row-line">
            <UInput v-model="r.k" class="w-52" placeholder="Header 名，如 X-Channel" />
            <UInput v-model="r.v" class="flex-1" placeholder="值，如 PC" />
            <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                     @click="form.headerRows.splice(i, 1)" />
          </div>
          <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                   @click="form.headerRows.push({ k: '', v: '' })">加一个请求头</UButton>
        </section>

        <section>
          <div class="sec-title flex items-center gap-3">自动登录
            <USwitch v-model="form.login.enabled" />
            <span class="muted" style="font-weight:400">执行前自动登录拿 token 注入请求头，401 自动重登一次</span>
          </div>
          <div v-if="form.login.enabled" class="flex flex-col gap-3" style="margin-top:10px">
            <UFormField label="登录接口" hint="从接口库搜索选择，或直接填「服务名 方法 路径」">
              <UInputMenu v-model="form.login.api" :items="loginOptions" create-item class="w-full"
                          placeholder="搜索登录接口，如 login" @update:search-term="searchLoginApis" />
            </UFormField>
            <div>
              <div class="muted" style="font-size:13px;margin-bottom:6px">登录参数</div>
              <div v-for="(r, i) in form.login.paramRows" :key="i" class="row-line">
                <UInput v-model="r.k" class="w-52" placeholder="参数名，如 cust_id" />
                <UInput v-model="r.v" class="flex-1" :type="isPwdKey(r.k) ? 'password' : 'text'"
                        placeholder="值；密码可填 ${ENV_LOGIN_PASSWORD} 走环境变量" />
                <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                         @click="form.login.paramRows.splice(i, 1)" />
              </div>
              <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                       @click="form.login.paramRows.push({ k: '', v: '' })">加一个参数</UButton>
            </div>
            <div class="grid grid-cols-3 gap-3">
              <UFormField label="token 提取路径" hint="响应 JSON 里的位置">
                <UInput class="w-full" v-model="form.login.token_path" placeholder="data.token" />
              </UFormField>
              <UFormField label="注入请求头名">
                <UInput class="w-full" v-model="form.login.header_name" placeholder="Authorization" />
              </UFormField>
              <UFormField label="值前缀">
                <UInput class="w-full" v-model="form.login.header_prefix" placeholder="Bearer " />
              </UFormField>
            </div>
          </div>
        </section>

        <section>
          <div class="sec-title flex items-center gap-3">数据库连接
            <USwitch v-model="form.db.enabled" />
            <span class="muted" style="font-weight:400">DB 断言 / SQL 参数来源用，只读查询，建议填只读账号</span>
          </div>
          <div v-if="form.db.enabled" class="flex flex-col gap-3" style="margin-top:10px">
            <p v-if="form.db.unsupported" class="muted" style="color:#c0392b">{{ form.db.unsupported }}</p>
            <UFormField label="数据库类型">
              <URadioGroup v-model="form.db.type" orientation="horizontal" @update:model-value="onDbType"
                           :items="[{ label: 'MySQL', value: 'mysql' },
                                    { label: 'SQLite（本地文件）', value: 'sqlite' }]" />
            </UFormField>
            <template v-if="form.db.type !== 'sqlite'">
              <div class="grid grid-cols-4 gap-3">
                <UFormField label="主机" class="col-span-2">
                  <UInput class="w-full" v-model="form.db.host" placeholder="10.0.0.5 或 db.test.internal" />
                </UFormField>
                <UFormField label="端口">
                  <UInput v-model.number="form.db.port" type="number" class="w-full" placeholder="3306" />
                </UFormField>
                <UFormField label="数据库名">
                  <UInput class="w-full" v-model="form.db.database" placeholder="如 trade" />
                </UFormField>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <UFormField label="用户名">
                  <UInput class="w-full" v-model="form.db.username" placeholder="只读账号，如 qa_ro" />
                </UFormField>
                <UFormField label="密码" hint="加密存储，回显掩码；保留 *** 表示不改">
                  <UInput class="w-full" v-model="form.db.password" type="password"
                          placeholder="数据库密码" />
                </UFormField>
              </div>
            </template>
            <UFormField v-else label="SQLite 文件路径" hint="仅适合本地演示/单机文件库">
              <UInput class="w-full" v-model="form.db.path" placeholder="/abs/path/mock.db" />
            </UFormField>
            <div class="flex items-center gap-3">
              <UButton color="neutral" variant="outline" size="sm" :loading="testingDb"
                       @click="testDb">测试连接</UButton>
              <span v-if="dbTestResult" :style="{ color: dbTestResult.ok ? '#0e6b5c' : '#c0392b', fontSize: '13px' }">
                {{ dbTestResult.message }}</span>
            </div>
          </div>
        </section>

        <section>
          <div class="sec-title">账号池</div>
          <p class="muted sec-hint">并发执行时租借账号避免串号，如有资金账号池、空仓账号池。账号逗号分隔。</p>
          <div v-for="(r, i) in form.poolRows" :key="i" class="row-line">
            <UInput v-model="r.name" class="w-44" placeholder="池名，如 funded" />
            <UInput v-model="r.accounts" class="flex-1" placeholder="账号，如 100001, 100002, 100003" />
            <UButton color="error" variant="ghost" size="sm" icon="i-lucide-trash-2"
                     @click="form.poolRows.splice(i, 1)" />
          </div>
          <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-plus"
                   @click="form.poolRows.push({ name: '', accounts: '' })">加一个账号池</UButton>
        </section>

        <UFormField label="失败通知 Webhook" :hint="webhookHint">
          <UInput class="w-full" v-model="form.webhook_url"
                  placeholder="企业微信/飞书机器人地址，执行失败时发摘要；不填不通知" />
        </UFormField>
      </div>
      </template>
      <template #footer>
        <div style="display:flex;justify-content:space-between;gap:8px;width:100%">
          <div style="display:flex;gap:8px">
            <UButton color="neutral" variant="outline" @click="fillMysql">填 MySQL 示例</UButton>
            <UButton color="neutral" variant="ghost" @click="fillMock">dev-mock 示例（仅本地演示）</UButton>
          </div>
          <div style="display:flex;gap:8px">
            <UButton color="neutral" variant="outline" @click="show = false">取消</UButton>
            <UButton color="primary" variant="solid" :loading="busy" @click="save">保存</UButton>
          </div>
        </div>
      </template>
    </UModal>
  </template>
</template>
<style scoped>
.sec-title { font-weight: 600; font-size: 15px; margin-bottom: 4px; }
.sec-hint { font-size: 13px; margin-bottom: 10px; }
.row-line { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }
</style>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { btn, space } from '../render'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
const props = defineProps({ pid: Number })
const rows = ref([]), show = ref(false), busy = ref(false), testingDb = ref(false)
const schedules = ref([]), showSchedule = ref(false), schedForm = ref({})
const form = ref(blankForm())
const serviceOptions = ref([]), loginOptions = ref([]), dbTestResult = ref(null)
const envOptions = computed(() => rows.value.map(e => ({ label: e.name, value: e.id })))
const webhookHint = computed(() => {
  const u = form.value.webhook_url || ''
  if (u.includes('qyapi.weixin.qq.com')) return '已识别：企业微信机器人'
  if (u.includes('open.feishu.cn')) return '已识别：飞书机器人'
  return u ? '未识别的 Webhook 域名，将按通用 JSON 发送' : '企业微信/飞书自动识别格式，只发失败摘要'
})
const envColumns = [
  { accessorKey: 'id', header: 'ID' },
  { accessorKey: 'name', header: '名称' },
  { id: 'base_urls', header: '服务地址',
    cell: ({ row }) => Object.entries(row.original.base_urls || {}).map(([k, v]) => `${k} → ${v}`).join('，') },
  { id: 'login', header: '自动登录', cell: ({ row }) => row.original.login_config?.api || '未配置' },
  { id: 'db', header: '数据库', cell: ({ row }) => dbLabel(row.original.db_config) },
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
function dbLabel(cfg) {
  if (!cfg) return '未配置'
  const t = cfg.type || (String(cfg.url || '').startsWith('mysql') ? 'mysql'
    : String(cfg.url || '').startsWith('postgres') ? 'postgres' : 'sqlite')
  if (t === 'sqlite') return `SQLite ${cfg.path || ''}`
  return `${t === 'mysql' ? 'MySQL' : 'PostgreSQL（暂未支持）'} ${cfg.host || ''}/${cfg.database || ''}`
}
function isPwdKey(k) { return /password|passwd|pwd|secret|token/i.test(k || '') }
function blankForm() {
  return { id: null, name: '',
    baseRows: [{ service: '', url: '' }], headerRows: [],
    login: { enabled: false, api: '', paramRows: [{ k: '', v: '' }],
             token_path: 'data.token', header_name: 'Authorization', header_prefix: 'Bearer ' },
    db: { enabled: false, type: 'mysql', host: '', port: 3306, database: '',
          username: '', password: '', path: '' },
    poolRows: [], webhook_url: '' }
}
async function load() {
  if (!props.pid) return
  rows.value = await api.environments(props.pid)
  schedules.value = await api.schedules(props.pid)
}
async function loadServices() {
  if (!props.pid) return
  try {
    const r = await api.apifoxServices(props.pid)
    serviceOptions.value = Object.keys(r.services || {})
  } catch { serviceOptions.value = [] }
}
let loginTimer = null
function searchLoginApis(term) {
  clearTimeout(loginTimer)
  loginTimer = setTimeout(async () => {
    try {
      const r = await api.contracts(props.pid, { keyword: term || 'login', page: 1, page_size: 20 })
      loginOptions.value = (r.items || []).map(o => o.api_key)
    } catch { loginOptions.value = [] }
  }, 300)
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
  form.value = blankForm()
  form.value.baseRows = [{ service: serviceOptions.value[0] || 'vonci', url: '' }]
  dbTestResult.value = null
  loadServices(); searchLoginApis('login')
  show.value = true
}
function parseDb(cfg) {
  const db = { enabled: !!cfg, type: 'mysql', host: '', port: 3306, database: '',
               username: '', password: '', path: '', unsupported: '' }
  if (!cfg) return db
  if (cfg.url || cfg.dsn) {  // 旧连接串拆回字段
    try {
      const u = new URL(String(cfg.url || cfg.dsn).replace(/^(mysql|mariadb|postgres|postgresql)(\+\w+)?:/, '$1:'))
      if (u.protocol === 'sqlite:') { db.type = 'sqlite'; db.path = u.pathname.replace(/^\//, '/'); return db }
      db.type = u.protocol.startsWith('postgres') ? 'postgres' : 'mysql'
      db.host = u.hostname; db.port = Number(u.port) || (db.type === 'mysql' ? 3306 : 5432)
      db.database = decodeURIComponent(u.pathname.replace(/^\//, ''))
      db.username = decodeURIComponent(u.username || '')
      db.password = u.password ? '***' : ''
      if (db.type === 'postgres') db.unsupported = '存量 PostgreSQL 配置暂未支持，请改用 MySQL/SQLite 后保存'
      return db
    } catch { /* 解析不了按原样保留在 path 里提示 */ }
  }
  db.type = cfg.type === 'postgresql' ? 'postgres' : (cfg.type || 'sqlite')
  db.host = cfg.host || ''; db.port = cfg.port || (db.type === 'postgres' ? 5432 : 3306)
  db.database = cfg.database || ''; db.username = cfg.username || ''
  db.password = cfg.password || ''; db.path = cfg.path || ''
  if (db.type === 'postgres') db.unsupported = '存量 PostgreSQL 配置暂未支持，请改用 MySQL/SQLite 后保存'
  return db
}
function openEdit(row) {
  const kv = (obj) => Object.entries(obj || {}).map(([k, v]) => ({ k, v: String(v) }))
  form.value = { id: row.id, name: row.name,
    baseRows: Object.entries(row.base_urls || {}).map(([service, url]) => ({ service, url })),
    headerRows: kv(row.headers),
    login: row.login_config
      ? { enabled: true, api: row.login_config.api || '',
          paramRows: kv(row.login_config.params).length ? kv(row.login_config.params) : [{ k: '', v: '' }],
          token_path: row.login_config.token_path || 'data.token',
          header_name: row.login_config.header_name || 'Authorization',
          header_prefix: row.login_config.header_prefix ?? 'Bearer ' }
      : blankForm().login,
    db: parseDb(row.db_config),
    poolRows: Object.entries(row.account_pool || {}).map(([name, accs]) =>
      ({ name, accounts: (accs || []).join(', ') })),
    webhook_url: row.webhook_url || '' }
  if (!form.value.baseRows.length) form.value.baseRows = [{ service: '', url: '' }]
  dbTestResult.value = null
  loadServices(); searchLoginApis('login')
  show.value = true
}
function onDbType(t) {
  if (t === 'mysql' && form.value.db.port === 5432) form.value.db.port = 3306
  form.value.db.unsupported = ''
  dbTestResult.value = null
}
function buildDb() {
  const d = form.value.db
  if (!d.enabled) return null
  if (d.type === 'sqlite') return { type: 'sqlite', path: d.path.trim() }
  return { type: d.type, host: d.host.trim(), port: Number(d.port) || 3306,
           database: d.database.trim(), username: d.username.trim(), password: d.password }
}
async function testDb() {
  testingDb.value = true; dbTestResult.value = null
  try {
    dbTestResult.value = await api.testDbConnection(props.pid, buildDb(), form.value.id)
  } catch (e) { dbTestResult.value = { ok: false, message: errText(e) } }
  testingDb.value = false
}
function fillMysql() {
  const f = form.value
  f.name = f.name || 'vonci 测试环境'
  f.baseRows = [{ service: 'vonci', url: 'http://10.0.0.5:8080' }]
  f.login = { enabled: true, api: 'vonci POST /api/v1/app/auth/login',
    paramRows: [{ k: 'cust_id', v: '100001' }, { k: 'password', v: '${ENV_LOGIN_PASSWORD}' }],
    token_path: 'data.token', header_name: 'Authorization', header_prefix: 'Bearer ' }
  f.db = { enabled: true, type: 'mysql', host: '10.0.0.5', port: 3306, database: 'trade',
           username: 'qa_ro', password: '', path: '' }
  f.poolRows = [{ name: 'funded', accounts: '100001, 100002' }]
  message.info('已填 MySQL 示例，改成你的测试环境地址与只读账号密码后保存')
}
function fillMock() {
  const f = form.value
  f.name = f.name || 'dev-mock 本地'
  f.baseRows = [{ service: 'vonci', url: 'http://127.0.0.1:9001' }]
  f.login = { enabled: true, api: 'vonci POST /api/login',
    paramRows: [{ k: 'cust_id', v: '100001' }, { k: 'password', v: '123456' }],
    token_path: 'data.token', header_name: 'Authorization', header_prefix: 'Bearer ' }
  f.db = { enabled: true, type: 'sqlite', host: '', port: 3306, database: '',
           username: '', password: '', path: 'dev-mock/mock.db' }
  f.poolRows = [{ name: 'funded', accounts: '100001, 100002' }]
  message.info('已填 dev-mock 示例（仅本地演示，登录密码 123456），保存后即可执行')
}
async function save() {
  busy.value = true
  try {
    const f = form.value
    const base_urls = {}
    for (const r of f.baseRows) if (r.service?.trim() && r.url?.trim()) base_urls[r.service.trim()] = r.url.trim()
    if (!Object.keys(base_urls).length) throw new Error('至少填一个服务地址')
    const headers = {}
    for (const r of f.headerRows) if (r.k?.trim()) headers[r.k.trim()] = r.v
    let login_config = null
    if (f.login.enabled) {
      if (!f.login.api?.trim()) throw new Error('自动登录已开启，请选择登录接口')
      const params = {}
      for (const r of f.login.paramRows) if (r.k?.trim()) params[r.k.trim()] = r.v
      login_config = { api: f.login.api.trim(), params, token_path: f.login.token_path,
                       header_name: f.login.header_name, header_prefix: f.login.header_prefix }
    }
    const account_pool = {}
    for (const r of f.poolRows) if (r.name?.trim())
      account_pool[r.name.trim()] = r.accounts.split(/[,，\s]+/).map(x => x.trim()).filter(Boolean)
    const body = { name: f.name, base_urls, headers, login_config,
                   db_config: buildDb(), account_pool, webhook_url: f.webhook_url || null }
    if (f.id) await api.updateEnvironment(props.pid, f.id, body)
    else await api.createEnvironment(props.pid, body)
    show.value = false; message.success('环境已保存'); await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function remove(row) {
  try { await confirm(`删除环境「${row.name}」？`) } catch { return }
  await api.deleteEnvironment(props.pid, row.id); await load()
}
onMounted(() => { load(); loadServices() })
</script>
