<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <UInput v-model="query" placeholder="检索知识正文（只返回 active，带出处）" class="min-w-0 flex-[1_1_220px] max-w-[300px]" @keyup.enter="search" />
      <UButton color="neutral" variant="outline" class="shrink-0 whitespace-nowrap" @click="search">检索</UButton>
      <UInput v-model="keyword" placeholder="筛选列表：编号 / 标题 / 来源" class="min-w-0 flex-[1_1_180px] max-w-64"
              icon="i-lucide-search" @update:model-value="onKeyword" />
      <span class="shrink-0 whitespace-nowrap text-[13px] text-[#515156]">筛选</span>
      <USelect v-model="statusFilter" class="w-[150px] shrink-0" :items="statusOptions" aria-label="知识状态筛选"
                @update:model-value="() => { page = 1; load() }" />
      <span class="spacer" />
      <UButton color="neutral" variant="outline" class="shrink-0 whitespace-nowrap"
               :loading="extracting" :disabled="extracting" @click="extract">接口库码值提取</UButton>
      <UButton color="primary" variant="solid" class="shrink-0 whitespace-nowrap" @click="openCreate">人工编写知识</UButton>
    </div>

    <UAlert v-if="hits.length" color="success" title="检索命中（带出处）" class="mb-4" variant="subtle">
      <template #actions>
        <UButton color="neutral" variant="ghost" size="xs" @click="hits = []; query = ''">清空</UButton>
      </template>
      <template #description>
        <p v-for="(h, i) in hits" :key="i" class="my-1">
          {{ h.paragraph }}
          <UBadge size="sm">{{ h.kb_id }} · {{ h.effective_date }}</UBadge>
        </p>
      </template>
    </UAlert>

    <UCard v-if="pendingConflicts.length" class="conflict-card">
      <template #header><strong>冲突待确认（{{ pendingConflicts.length }}）— 不自行选边，用户裁决后生成知识草案</strong></template>
      <div v-for="c in pendingConflicts" :key="c.id" style="margin-bottom:24px">
        <p><b>{{ c.topic }}</b></p>
        <p>新口径：{{ c.new_claim }} <UBadge size="sm">{{ c.new_source }}</UBadge></p>
        <p>旧口径：{{ c.existing_claim }} <UBadge size="sm">{{ c.existing_source }}</UBadge></p>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <UInput v-model="rulings[c.id]" style="flex:1;min-width:220px" placeholder="裁决结论，如：以新口径为准，资金不足拒绝下单不做部分冻结" />
          <UButton color="primary" variant="solid" :loading="actingConflict === c.id" :disabled="!!actingConflict" @click="rule(c)">裁决生成草案</UButton>
          <UButton color="neutral" variant="outline" :disabled="!!actingConflict" @click="dismiss(c)">忽略</UButton>
        </div>
      </div>
    </UCard>

    <UAlert v-if="conflictLines.length" color="warning" :title="`CONFLICT 标注聚合（${conflictLines.length}）`" class="mb-4" variant="subtle">
      <template #description>
        <p v-for="(l, i) in conflictLines" :key="i" class="my-1">
          <UBadge color="warning" size="sm">{{ l.kb_id }}</UBadge> {{ l.line }}
        </p>
      </template>
    </UAlert>

    <div v-if="pendingDrafts.length" style="margin-bottom:24px">
      <h4>待采纳知识草案（六来源：需求蒸馏/冲突裁决/对话沉淀/接口库提取/失败教训/人工）</h4>
      <DraftCard v-for="d in pendingDrafts" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
    </div>

    <div class="page-card overflow-x-auto">
      <UTable :loading="loading" :empty="keyword ? '没有匹配的知识条目，换个关键词试试' : '暂无知识条目，点上方「人工编写知识」添加，或从接口库提取码值'"
              :columns="columns" :data="rows" :ui="{ tr: 'cursor-pointer' }"
              @select="(e, row) => open(row.original)" />
    </div>
    <ListPager :page="page" :page-size="pageSize" :total="total" :all-total="allTotal"
               @update:page="(p) => { page = p; load() }"
               @update:page-size="(s) => { pageSize = s; page = 1; load() }" />

    <USlideover v-model:open="show" :title="detail ? detail.id + ' ' + detail.title : ''" :ui="{ content: 'max-w-xl' }">
      <template #body>
        <template v-if="detail">
          <p>来源 {{ sourceLabels[detail.source_type] }} · {{ detail.source_ref }} ·
             生效 {{ detail.effective_date }} · 状态 {{ detail.status }}</p>
          <pre class="mono kb-content">{{ detail.content }}</pre>
          <UButton color="primary" variant="solid" @click="openEdit">编辑生成修订草案</UButton>
        </template>
      </template>
    </USlideover>

    <UModal v-model:open="showForm" :title="form.kb_id ? '编辑知识（生成修订草案）' : '人工编写知识（生成草案）'" :ui="{ content: 'w-[min(560px,calc(100vw-32px))] max-w-none' }">
      <template #body>
      <div class="flex flex-col gap-3">
        <UFormField label="标题" required><UInput class="w-full" v-model="form.title" /></UFormField>
        <UFormField label="正文" required>
          <UTextarea class="w-full" v-model="form.content" :rows="8" placeholder="写清业务规则与出处，如：委托状态已报→部成→已成，撤单后为已撤" />
        </UFormField>
        <UFormField label="来源出处">
          <UInput class="w-full" v-model="form.source_ref" placeholder="如 业务手册/监管规则摘录" />
        </UFormField>
      </div>
      </template>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px;width:100%">
          <UButton color="neutral" variant="outline" @click="showForm = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="busy" @click="save">生成草案</UButton>
        </div>
      </template>
    </UModal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted, onUnmounted } from 'vue'
import { badge, space } from '../render'
import { message, confirm, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
import ListPager from '../components/ListPager.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), conflicts = ref([]), conflictLines = ref([]), pendingDrafts = ref([])
const sourceLabels = ref({}), query = ref(''), hits = ref([]), statusFilter = ref('all')
const keyword = ref(''), page = ref(1), pageSize = ref(50), total = ref(0), allTotal = ref(0)
let kwTimer = null
function onKeyword() { clearTimeout(kwTimer); kwTimer = setTimeout(() => { page.value = 1; load() }, 300) }
const detail = ref(null), show = ref(false), showForm = ref(false), busy = ref(false), extracting = ref(false)
const loading = ref(true), actingConflict = ref(null)
let unmounted = false
onUnmounted(() => { unmounted = true; clearTimeout(kwTimer) })
const form = ref({}), rulings = ref({}), refreshKey = ref(0)
const pendingConflicts = computed(() => conflicts.value.filter(c => c.status === 'pending'))
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: 'active 生效', value: 'active' },
  { label: 'conflict 冲突中', value: 'conflict' },
  { label: 'deprecated 已废弃', value: 'deprecated' },
]
const columns = [
  { accessorKey: 'id', header: '编号' },
  { accessorKey: 'title', header: '标题' },
  { id: 'source', header: '来源', cell: ({ row }) => space([
        badge('neutral', sourceLabels.value[row.original.source_type] || row.original.source_type),
        h('span', { class: 'muted' }, row.original.source_ref) ]) },
  { accessorKey: 'effective_date', header: '生效日期' },
  { id: 'status', header: '状态', cell: ({ row }) => space([
      badge({ active: 'success', conflict: 'warning', deprecated: 'neutral' }[row.original.status], row.original.status),
      ...(row.original.conflict_lines?.length ? [badge('error', 'CONFLICT')] : []) ]) },
  { id: 'supersedes', header: '取代', cell: ({ row }) => row.original.supersedes?.join(', ') || '-' },
]
async function load() {
  if (!props.pid) return
  loading.value = true
  try {
    const kb = await api.knowledge(props.pid, {
      status: statusFilter.value === 'all' ? '' : statusFilter.value,
      keyword: keyword.value.trim(), page: page.value, page_size: pageSize.value })
    rows.value = kb.items; conflictLines.value = kb.conflict_lines; sourceLabels.value = kb.source_labels
    total.value = kb.total; allTotal.value = kb.all_total; page.value = kb.page
    conflicts.value = await api.conflicts(props.pid)
    pendingDrafts.value = await api.drafts(props.pid, 'knowledge', 'pending')
    refreshKey.value++
  } finally { loading.value = false }
}
async function search() {
  hits.value = query.value ? await api.searchKnowledge(props.pid, query.value) : []
  if (query.value && !hits.value.length) message.info('active 知识中未命中')
}
async function open(row) { detail.value = await api.knowledgeDetail(props.pid, row.id); show.value = true }
function openCreate() { form.value = { title: '', content: '', source_ref: '' }; showForm.value = true }
function openEdit() {
  form.value = { kb_id: detail.value.id, title: detail.value.title,
                 content: detail.value.content, source_ref: detail.value.source_ref }
  show.value = false; showForm.value = true
}
async function save() {
  busy.value = true
  try {
    await api.createKnowledgeDraft(props.pid, { ...form.value, source_type: 'manual' })
    showForm.value = false; message.success('知识草案已生成，采纳后落 Git'); await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function extract() {
  if (extracting.value) return
  extracting.value = true
  try {
    await api.contractExtract(props.pid)
    message.success('接口库码值提取草案已生成')
    if (!unmounted) load()  // 列表刷新不阻塞 Toast；已切页不串页刷新
  } catch (e) { message.error(errText(e)) }
  extracting.value = false
}
async function rule(c) {
  if (actingConflict.value) return
  if (!rulings.value[c.id]) return message.warning('先写裁决结论')
  actingConflict.value = c.id
  try {
    await api.ruleConflict(c.id, rulings.value[c.id])
    message.success('裁决草案已生成，采纳后旧条目 deprecated'); await load()
  } catch (e) { message.error(errText(e)) }
  finally { actingConflict.value = null }
}
async function dismiss(c) {
  if (actingConflict.value) return
  try { await confirm(`确认忽略冲突「${c.topic}」？忽略后将不再在待确认列表显示。`, '忽略冲突') } catch { return }
  actingConflict.value = c.id
  try { await api.dismissConflict(c.id); message.info('已忽略该冲突'); await load() }
  catch (e) { message.error(errText(e)) }
  finally { actingConflict.value = null }
}
onMounted(load)
</script>
<style scoped>
.conflict-card { margin-bottom: 14px; border: 1px solid #d9d9df; border-left: 2px solid #8f4c04;
  border-radius: 16px; }
.kb-content { background: #f5f5f7; padding: 12px; border-radius: 10px; }
</style>
