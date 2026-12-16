<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <span>覆盖率（全量统计）：<b class="ok-text">已同步 {{ cov.summary?.synced ?? 0 }}</b> /
        <b class="warn-text">已过期 {{ cov.summary?.stale ?? 0 }}</b> /
        <b class="muted">未覆盖 {{ cov.summary?.uncovered ?? 0 }}</b></span>
      <span class="spacer" />
      <UInput v-model="keyword" placeholder="搜索：编号 / 标题 / 标签 / 需求点" class="w-72 max-w-[80vw]"
              icon="i-lucide-search" @update:model-value="onKeyword" />
      <input ref="fileInput" type="file" accept=".xlsx,.xls" class="hidden"
             @change="(e) => { importExcel(e.target.files[0]); e.target.value = '' }" />
      <UButton color="primary" icon="i-lucide-plus" class="shrink-0 whitespace-nowrap" @click="openCreate">手动新增</UButton>
      <UButton color="neutral" variant="outline" icon="i-lucide-upload" class="shrink-0 whitespace-nowrap" @click="showImportGuide = true">Excel 存量导入</UButton>
      <a :href="allTotal ? api.exportFunctionalCases(pid, 'markdown') : undefined"
         :class="{ 'pointer-events-none': !allTotal }" :title="allTotal ? '' : '暂无功能用例，无法导出'">
        <UButton color="neutral" variant="outline" class="shrink-0 whitespace-nowrap" :disabled="!allTotal">导出 Markdown</UButton></a>
      <a :href="allTotal ? api.exportFunctionalCases(pid, 'csv') : undefined"
         :class="{ 'pointer-events-none': !allTotal }" :title="allTotal ? '' : '暂无功能用例，无法导出'">
        <UButton color="neutral" variant="outline" class="shrink-0 whitespace-nowrap" :disabled="!allTotal">导出 CSV</UButton></a>
    </div>
    <div class="page-card overflow-x-auto">
      <UTable :loading="loading" :empty="keyword ? '没有匹配的功能用例，换个关键词试试' : '暂无功能用例，去对话里粘贴需求生成'"
              :columns="columns" :data="rows"
              :ui="{ tr: 'cursor-pointer' }" @select="(e, row) => open(row.original)" />
    </div>
    <ListPager :page="page" :page-size="pageSize" :total="total" :all-total="allTotal"
               @update:page="(p) => { page = p; loadCases() }"
               @update:page-size="(s) => { pageSize = s; page = 1; loadCases() }" />
    <UModal v-model:open="showImportGuide" title="Excel 导入功能用例"
            :ui="{ content: 'w-[min(640px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-3 text-sm leading-relaxed">
          <p>把存量用例表导入为草案，逐条确认采纳后才落盘，不会直接覆盖现有用例。</p>
          <ul class="fc-guide">
            <li>文件格式：.xlsx（.xls 旧格式请先另存为 .xlsx）</li>
            <li>表头行（前 5 行内）：<b>标题 / 前置条件 / 步骤 / 预期结果 / 标签</b>，标签可空</li>
            <li>一行一条用例；标题必填且不能重复，步骤与预期结果必填</li>
            <li>前置/步骤/预期多条时单元格内换行，或用 1. 2. 编号分隔</li>
            <li>预期要写可判定标准（至少 4 字）；校验不通过的行会报工作表与行号，补齐后重新导入</li>
          </ul>
          <p class="muted">没有现成表就先下载标准模板，按示例行填写（导入前删掉或改掉示例行）。</p>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full flex-wrap justify-end gap-2">
          <a :href="api.importTemplateUrl(pid)" download>
            <UButton color="neutral" variant="outline" icon="i-lucide-download">下载标准模板</UButton></a>
          <UButton color="neutral" variant="outline" @click="showImportGuide = false">取消</UButton>
          <UButton color="primary" variant="solid" icon="i-lucide-upload" :loading="importing"
                   @click="fileInput.click()">选择 Excel 文件导入</UButton>
        </div>
      </template>
    </UModal>
    <UModal v-model:open="showCreate" title="手动新增功能用例"
            :ui="{ content: 'w-[min(720px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-3">
          <UAlert v-if="formErrors.length" color="error" variant="subtle" title="校验未通过，未落盘">
            <template #description>
              <p v-for="(e, i) in formErrors" :key="i">{{ e }}</p>
            </template>
          </UAlert>
          <UFormField label="标题" required>
            <UInput class="w-full" v-model="form.title" placeholder="一条可独立验证的场景，如：限价委托下单成功" />
          </UFormField>
          <UFormField label="所属需求点" hint="可多选；不选则为存量用例，后续可在需求点页追溯补齐">
            <USelect class="w-full" v-model="form.requirement_points" multiple
                     :items="rpOptions" :loading="rpLoading"
                     :placeholder="rpOptions.length ? '选择需求点（可多选）' : '暂无需求点，可先不选'" />
          </UFormField>
          <UFormField label="前置条件" hint="一行一条，可空">
            <UTextarea class="w-full" v-model="form.preconditions" :rows="3"
                       placeholder="已登录交易账号&#10;可用资金充足" />
          </UFormField>
          <UFormField label="操作步骤" required hint="一行一步">
            <UTextarea class="w-full" v-model="form.steps" :rows="4"
                       placeholder="输入证券代码与限价价格&#10;输入委托数量并确认下单" />
          </UFormField>
          <UFormField label="验证点" required hint="一行一条可判定的预期">
            <UTextarea class="w-full" v-model="form.verification_points" :rows="4"
                       placeholder="委托提交成功并返回委托编号&#10;可用资金按委托金额冻结" />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showCreate = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="creating" @click="createCase">保存落盘</UButton>
        </div>
      </template>
    </UModal>
    <UModal v-model:open="showImport" title="Excel 导入结果（草案逐条采纳）" :ui="{ content: 'w-[min(768px,calc(100vw-32px))] max-w-none' }">
      <template #body>
      <p v-if="importResult">共 {{ importResult.total_rows ?? importResult.total }} 行数据，
        生成草案 {{ importResult.created.length }} 条，
        校验未通过跳过 {{ importResult.skipped.length }} 条<span v-if="mappingText">；列映射 {{ mappingText }}</span></p>
      <UAlert v-if="importResult?.skipped?.length" color="error" variant="subtle" class="my-2"
              :title="`${importResult.skipped.length} 行校验未通过（未生成草案，补齐后重新导入）`">
        <template #description>
          <p v-for="(sk, i) in importResult.skipped" :key="i">
            {{ sk.sheet }} 第 {{ sk.row }} 行：{{ sk.reason }}</p>
        </template>
      </UAlert>
      <p v-for="(w, i) in importResult?.warnings || []" :key="'w' + i" class="warn-text">{{ w }}</p>
      <p v-if="importResult && !importResult.created.length && !importResult.skipped.length" class="muted">
        没有解析到用例行，检查表头是否在前 5 行内（标题/前置条件/步骤/预期结果）。</p>
      <DraftCard v-for="d in importResult?.created || []" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showImport = false">取消</UButton>
          <UButton color="primary" variant="solid" @click="showImport = false">完成</UButton>
        </div>
      </template>
    </UModal>
    <USlideover v-model:open="show" :title="detail ? detail.id + ' ' + detail.title : ''"
                :ui="{ content: 'max-w-xl' }">
      <template #body>
        <template v-if="detail">
          <h4>前置条件</h4>
          <ol v-if="detail.preconditions?.length" class="fc-list">
            <li v-for="(p, i) in detail.preconditions" :key="i">{{ p }}</li></ol>
          <p v-else class="muted">无</p>
          <h4>操作步骤</h4>
          <ol v-if="detail.steps?.length" class="fc-steps">
            <li v-for="(s, i) in detail.steps" :key="i">
              <p class="fc-step-action"><span class="fc-step-no">{{ stepNo(s, i) }}</span>{{ stepAction(s) }}</p>
              <ul v-if="stepAssertions(s).length" class="fc-expects">
                <li v-for="(a, j) in stepAssertions(s)" :key="j">
                  <span class="muted">预期：</span>{{ a.expect || a.text || '' }}
                  <UBadge v-if="a.verifies" size="sm" color="neutral" variant="subtle" class="ml-1">
                    {{ vpLabel(a.verifies) }}</UBadge>
                </li>
              </ul>
            </li>
          </ol>
          <p v-else class="muted">无</p>
          <h4>所属需求点</h4>
          <p v-if="detail.requirement_point_details?.length">
            <UBadge v-for="r in detail.requirement_point_details" :key="r.id" size="sm" color="primary" class="mr-1">
              {{ r.id }} {{ r.title }}</UBadge></p>
          <p v-else class="muted">未关联需求点（存量用例）</p>
          <h4>验证点</h4>
          <p v-for="vp in detail.verification_points" :key="vp.id"><b>{{ vp.id }}</b>
            <UBadge v-if="vp.requirement_point" size="sm" color="neutral" variant="subtle">{{ vp.requirement_point }}</UBadge>
            <UBadge v-if="vp.coverage_status" size="sm" variant="subtle"
                    :color="covType[vp.coverage_status]">{{ covLabel[vp.coverage_status] }}</UBadge>：{{ vp.expect }}</p>
          <h4>关联接口用例</h4><p>{{ detail.api_cases?.join(', ') || '无' }}</p>
        </template>
      </template>
    </USlideover>
  </template>
</template>
<script setup>
import { ref, h, computed, onMounted } from 'vue'
import { badge, btn, space } from '../render'
import { useRouter } from 'vue-router'
const router = useRouter()
import { api } from '../api'
import { message, errText } from '../ui'
import DraftCard from './DraftCard.vue'
import ListPager from '../components/ListPager.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), cov = ref({}), detail = ref(null), show = ref(false), loading = ref(true)
const keyword = ref(''), page = ref(1), pageSize = ref(50), total = ref(0), allTotal = ref(0)
let kwTimer = null
function onKeyword() { clearTimeout(kwTimer); kwTimer = setTimeout(() => { page.value = 1; loadCases() }, 300) }
const showImport = ref(false), importResult = ref(null), refreshKey = ref(0), fileInput = ref(null)
const showImportGuide = ref(false), importing = ref(false)
const showCreate = ref(false), creating = ref(false), formErrors = ref([])
const rpOptions = ref([]), rpLoading = ref(false)
const form = ref({ title: '', preconditions: '', steps: '', verification_points: '', requirement_points: [] })
const covLabel = { synced: '已同步', stale: '已过期', uncovered: '未覆盖' }
// 未覆盖只是还没生成接口用例，正常状态，中性色不报警
const covType = { synced: 'success', stale: 'warning', uncovered: 'neutral' }
// column_mapping 形如 {工作表: {字段: 表头}}，展开成「标题列=标题」人话
const mappingText = computed(() => Object.entries(importResult.value?.column_mapping || {})
  .flatMap(([sheet, cols]) => Object.entries(cols || {})
    .map(([field, header]) => `${sheet}·${{ title: '标题', preconditions: '前置', steps: '步骤', expected: '预期', tags: '标签' }[field] || field}=${header}`))
  .join('，'))
// 步骤两种形态：结构化 {no, action, assertions:[{verifies, expect}]} 或纯文本
const stepNo = (s, i) => (typeof s === 'object' && s?.no) || i + 1
const stepAction = (s) => typeof s === 'string' ? s : (s?.action || s?.text || '')
const stepAssertions = (s) => (typeof s === 'object' && Array.isArray(s?.assertions)) ? s.assertions : []
// writer 常写 VP-01，展开成完整验证点编号 FC-0002-V1
function vpLabel(v) {
  const m = String(v).match(/^VP-?0*(\d+)$/i)
  return m && detail.value?.id ? `${detail.value.id}-V${m[1]}` : v
}
// 列表验证点列：汇总 + 进度条，逐条进详情看，不摆标签墙
function vpSummary(vps) {
  if (!vps.length) return h('span', { class: 'muted' }, '—')
  const n = (st) => vps.filter(v => v.coverage_status === st).length
  const synced = n('synced'), stale = n('stale'), uncovered = vps.length - synced - stale
  const parts = [`${vps.length} 个验证点`]
  if (synced) parts.push(`已同步 ${synced}`)
  if (stale) parts.push(`已过期 ${stale}`)
  if (uncovered) parts.push(`未覆盖 ${uncovered}`)
  const pct = Math.round(synced / vps.length * 100)
  return h('div', { class: 'vp-summary' }, [
    h('span', { class: stale ? 'warn-text' : 'muted' }, parts.join(' · ')),
    h('div', { class: 'vp-bar' }, [h('div', { class: 'vp-bar-fill', style: `width:${pct}%` })]),
  ])
}
const columns = [
  { accessorKey: 'id', header: '编号' },
  { accessorKey: 'title', header: '标题',
    cell: ({ row }) => h('span', { class: 'block max-w-[460px] truncate', title: row.original.title }, row.original.title) },
  { accessorKey: 'version', header: '版本' },
  { accessorKey: 'status', header: '状态', cell: ({ row }) => ({ active: '生效中', deprecated: '已废弃', draft: '草稿' }[row.original.status] || row.original.status) },
  { id: 'rp', header: '所属需求点', cell: ({ row }) => space(
      (row.original.requirement_points || []).map(id =>
        badge('primary', `${id} ${row.original.requirement_point_titles?.[id] || ''}`.trim()))) },
  { id: 'vp', header: '验证点覆盖', cell: ({ row }) =>
      vpSummary(row.original.verification_points || []) },
  { id: 'act', header: '操作', cell: ({ row }) => btn('生成接口用例', { color: 'primary',
      onClick: () => router.push({ path: '/chat', query: { prefill: `为 ${row.original.id} 生成接口用例`, autosend: '1' } }) }) },
]
async function open(row) { detail.value = await api.functionalCase(props.pid, row.id); show.value = true }
async function loadCases() {
  if (!props.pid) return
  loading.value = true
  try {
    const r = await api.functionalCases(props.pid, {
      keyword: keyword.value.trim(), page: page.value, page_size: pageSize.value })
    rows.value = r.items; total.value = r.total; allTotal.value = r.all_total; page.value = r.page
  } finally { loading.value = false }
}
async function load() {
  if (!props.pid) return
  // 后端逐请求重解析资产文件且 CPU 串行，并行发两个重请求只会互相拖慢；
  // 顺序加载：列表先出，覆盖率随后填
  await loadCases()
  cov.value = await api.coverage(props.pid)  // 覆盖率全量口径
  refreshKey.value++
}
async function importExcel(file) {
  if (!file) return
  if (!/\.xlsx$/i.test(file.name)) {
    message.error('只支持 .xlsx 文件（.xls 请先用 Excel 另存为 .xlsx）'); return
  }
  importing.value = true
  try {
    importResult.value = await api.importExcel(props.pid, file)
    showImportGuide.value = false
    showImport.value = true
    const bad = importResult.value.skipped.length
    if (bad) message.warning(`已生成 ${importResult.value.created.length} 条草案，${bad} 行校验未通过，见导入结果`)
    else message.success(`已生成 ${importResult.value.created.length} 条功能用例草案，逐条采纳`)
  } catch (e) { message.error(errText(e)) }
  importing.value = false
}
async function openCreate() {
  form.value = { title: '', preconditions: '', steps: '', verification_points: '', requirement_points: [] }
  formErrors.value = []
  showCreate.value = true
  rpLoading.value = true
  try {
    const r = await api.requirementPoints(props.pid, { page: 1, page_size: 200 })
    rpOptions.value = r.points.filter(x => x.status !== 'deprecated')
      .map(x => ({ label: `${x.id} ${x.title}`, value: x.id }))
  } catch (e) { message.error(errText(e)) }
  rpLoading.value = false
}
const lines = (t) => t.split('\n').map(x => x.replace(/^\s*\d+[.、)）]\s*/, '').trim()).filter(Boolean)
async function createCase() {
  const body = { title: form.value.title.trim(),
    preconditions: lines(form.value.preconditions), steps: lines(form.value.steps),
    verification_points: lines(form.value.verification_points),
    requirement_points: form.value.requirement_points }
  formErrors.value = [
    !body.title && '标题不能为空',
    !body.steps.length && '操作步骤不能为空（至少写一步）',
    !body.verification_points.length && '验证点不能为空（至少写一条可判定的预期）',
    ...body.verification_points.filter(v => v.length < 4)
      .map(v => `验证点过短不可判定：「${v}」（至少 4 字）`),
  ].filter(Boolean)
  if (formErrors.value.length) return
  creating.value = true
  try {
    const r = await api.createFunctionalCase(props.pid, body)
    message.success(`功能用例 ${r.id} 已落盘 ${r.file}`)
    showCreate.value = false
    keyword.value = r.id; page.value = 1
    await load()
  } catch (e) {
    const errs = e.response?.data?.detail?.errors
    formErrors.value = errs?.length ? errs.map(x => x.message || String(x)) : [errText(e)]
  }
  creating.value = false
}
onMounted(load)
</script>
<style scoped>
.fc-list { margin: 0; padding-left: 20px; line-height: 1.7; }
.fc-steps { margin: 0; padding: 0; list-style: none; }
.fc-steps > li { padding: 12px 0; border-top: 1px solid #e3e3e8; }
.fc-steps > li:first-child { border-top: 0; padding-top: 0; }
.fc-step-action { margin: 0; line-height: 1.7; }
.fc-step-no { display: inline-flex; align-items: center; justify-content: center;
  width: 20px; height: 20px; border-radius: 50%; background: #f5f5f7; color: #515156;
  font-size: 12px; font-weight: 600; margin-right: 8px; vertical-align: 1px; }
.fc-expects { margin: 6px 0 0 28px; padding: 0; list-style: none; line-height: 1.7; }
.vp-summary { min-width: 150px; }
.vp-bar { height: 4px; border-radius: 2px; background: #e3e3e8; margin-top: 6px; overflow: hidden; }
.vp-bar-fill { height: 100%; border-radius: 2px; background: #0e6b5c; }
.fc-guide { margin: 0; padding-left: 20px; line-height: 1.8; }
</style>
