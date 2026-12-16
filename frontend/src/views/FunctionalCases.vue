<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <span>覆盖率（全量统计）：<b class="ok-text">已同步 {{ cov.summary?.synced ?? 0 }}</b> /
        <b class="warn-text">已过期 {{ cov.summary?.stale ?? 0 }}</b> /
        <b class="err-text">未覆盖 {{ cov.summary?.uncovered ?? 0 }}</b></span>
      <span class="spacer" />
      <UInput v-model="keyword" placeholder="搜索：编号 / 标题 / 标签 / 需求点" class="w-72 max-w-[80vw]"
              icon="i-lucide-search" @update:model-value="onKeyword" />
      <input ref="fileInput" type="file" accept=".xlsx,.xls" class="hidden"
             @change="(e) => { importExcel(e.target.files[0]); e.target.value = '' }" />
      <UButton color="primary" icon="i-lucide-upload" @click="fileInput.click()">Excel 存量导入</UButton>
      <a :href="api.exportFunctionalCases(pid, 'markdown')"><UButton color="neutral" variant="outline">导出 Markdown</UButton></a>
      <a :href="api.exportFunctionalCases(pid, 'csv')"><UButton color="neutral" variant="outline">导出 CSV</UButton></a>
    </div>
    <div class="page-card overflow-x-auto">
      <UTable :loading="loading" :empty="keyword ? '没有匹配的功能用例，换个关键词试试' : '暂无功能用例，去对话里粘贴需求生成'"
              :columns="columns" :data="rows"
              :ui="{ tr: 'cursor-pointer' }" @select="(e, row) => open(row.original)" />
    </div>
    <ListPager :page="page" :page-size="pageSize" :total="total" :all-total="allTotal"
               @update:page="(p) => { page = p; loadCases() }"
               @update:page-size="(s) => { pageSize = s; page = 1; loadCases() }" />
    <UModal v-model:open="showImport" title="Excel 导入结果（草案逐条采纳）" :ui="{ content: 'max-w-3xl' }">
      <template #body>
      <p v-if="importResult">共解析 {{ importResult.total }} 条，生成草案 {{ importResult.created.length }} 条，
        跳过 {{ importResult.skipped.length }} 条；列映射 {{ JSON.stringify(importResult.column_mapping) }}</p>
      <p v-for="(w, i) in importResult?.warnings || []" :key="'w' + i" class="warn-text">{{ w }}</p>
      <p v-for="(sk, i) in importResult?.skipped || []" :key="i" class="warn-text">
        跳过 {{ sk.sheet }} 第 {{ sk.row }} 行：{{ sk.reason }}</p>
      <DraftCard v-for="d in importResult?.created || []" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
      </template>
    </UModal>
    <USlideover v-model:open="show" :title="detail ? detail.id + ' ' + detail.title : ''"
                :ui="{ content: 'max-w-xl' }">
      <template #body>
        <template v-if="detail">
          <h4>前置条件</h4><ol><li v-for="p in detail.preconditions" :key="p">{{ p }}</li></ol>
          <h4>操作步骤</h4><ol><li v-for="s in detail.steps" :key="s">{{ s }}</li></ol>
          <h4>所属需求点</h4>
          <p v-if="detail.requirement_point_details?.length">
            <UBadge v-for="r in detail.requirement_point_details" :key="r.id" size="sm" color="primary" class="mr-1">
              {{ r.id }} {{ r.title }}</UBadge></p>
          <p v-else class="muted">未关联需求点（存量用例）</p>
          <h4>验证点</h4>
          <p v-for="vp in detail.verification_points" :key="vp.id"><b>{{ vp.id }}</b>
            <UBadge v-if="vp.requirement_point" size="sm">{{ vp.requirement_point }}</UBadge>：{{ vp.expect }}</p>
          <h4>关联接口用例</h4><p>{{ detail.api_cases?.join(', ') || '无' }}</p>
        </template>
      </template>
    </USlideover>
  </template>
</template>
<script setup>
import { ref, h, onMounted } from 'vue'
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
const covLabel = { synced: '已同步', stale: '已过期', uncovered: '未覆盖' }
const covType = { synced: 'success', stale: 'warning', uncovered: 'error' }
const columns = [
  { accessorKey: 'id', header: '编号' },
  { accessorKey: 'title', header: '标题',
    cell: ({ row }) => h('span', { class: 'block max-w-[460px] truncate', title: row.original.title }, row.original.title) },
  { accessorKey: 'version', header: '版本' },
  { accessorKey: 'status', header: '状态', cell: ({ row }) => ({ active: '生效中', deprecated: '已废弃', draft: '草稿' }[row.original.status] || row.original.status) },
  { id: 'rp', header: '所属需求点', cell: ({ row }) => space(
      (row.original.requirement_points || []).map(id =>
        badge('primary', `${id} ${row.original.requirement_point_titles?.[id] || ''}`.trim()))) },
  { id: 'vp', header: '验证点覆盖', cell: ({ row }) => { const vps = row.original.verification_points || []
      return space([...vps.slice(0, 6).map(vp =>
        badge(covType[vp.coverage_status], `${vp.id} ${covLabel[vp.coverage_status]}`)),
        ...(vps.length > 6 ? [badge('neutral', `+${vps.length - 6}`)] : [])]) } },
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
  try {
    importResult.value = await api.importExcel(props.pid, file)
    showImport.value = true
    message.success(`已生成 ${importResult.value.created.length} 条功能用例草案，逐条采纳`)
  } catch (e) { message.error(errText(e)) }
}
onMounted(load)
</script>
