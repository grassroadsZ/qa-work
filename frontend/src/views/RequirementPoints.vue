<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <template v-else>
    <div class="toolbar">
      <span>需求点追溯（全量统计）：<b class="ok-text">已覆盖 {{ summary.covered ?? 0 }}</b> /
        <b class="warn-text">需复查 {{ summary.needs_review ?? 0 }}</b> /
        <b class="warn-text">未覆盖 {{ summary.uncovered ?? 0 }}</b> /
        已废弃 {{ summary.deprecated ?? 0 }}</span>
      <span class="spacer" />
      <UInput v-model="keyword" placeholder="搜索：编号 / 标题 / 规则 / 关联用例" class="w-72 max-w-[80vw]"
              icon="i-lucide-search" @update:model-value="onKeyword" />
      <UButton color="neutral" variant="outline" icon="i-lucide-sparkles" @click="openSuggest">AI 补点</UButton>
      <UButton color="primary" icon="i-lucide-plus" @click="openCreate">新增需求点</UButton>
    </div>
    <p class="muted" style="margin:0 0 24px">
      链路：需求 → 需求评审 → 需求点 → 功能用例 → 接口用例。途中补充新点先落盘为未覆盖，
      改规则后关联功能用例标需复查，可一键生成/修订草案。</p>
    <div v-if="loading || allTotal" class="page-card overflow-x-auto">
      <UTable :loading="loading" v-model:expanded="expanded"
              :empty="keyword ? '没有匹配的需求点，换个关键词试试' : '暂无数据'"
              :columns="columns" :data="rows" :ui="{ tr: 'cursor-pointer' }"
              @select="(e, row) => open(row.original)">
        <template #expanded="{ row }">
          <div class="rp-expanded">
            <div>
              <h4>业务规则</h4>
              <p>{{ row.original.rule || '（未填）' }}</p>
            </div>
            <div>
              <h4>边界/异常</h4>
              <p>{{ row.original.boundary || '（未填）' }}</p>
            </div>
            <div v-if="row.original.source_excerpt">
              <h4>来源段落</h4>
              <p class="muted">{{ row.original.source_excerpt }}</p>
            </div>
            <div v-if="row.original.clarifications">
              <h4>澄清结论</h4>
              <p>{{ row.original.clarifications }}</p>
            </div>
            <p v-if="row.original.requirement" class="rp-expanded-src">
              来源需求：
              <a href="#" class="req-link" :title="row.original.requirement"
                 @click.prevent="openRequirement(row.original)">
                {{ row.original.requirement_title || '查看原文' }}</a>
              <span class="ml-2 break-all font-mono text-[12.5px] text-[#5c5c61]">{{ row.original.requirement }}</span>
            </p>
          </div>
        </template>
      </UTable>
    </div>
    <ListPager v-if="allTotal" :page="page" :page-size="pageSize" :total="total" :all-total="allTotal"
               @update:page="(p) => { page = p; load() }"
               @update:page-size="(s) => { pageSize = s; page = 1; load() }" />
    <UAlert v-if="!loading && !allTotal" color="neutral" variant="subtle" class="mt-3"
            title="还没有需求点" description="在对话里粘贴需求，评审计划卡会拆出需求点；也可以在这里手动新增或 AI 补点。" />

    <USlideover v-model:open="show" :title="detail ? detail.id + ' ' + detail.title : ''"
                :ui="{ content: 'max-w-xl' }">
      <template #body>
        <template v-if="detail">
          <p>
            <UBadge size="sm" :color="covType[detail.coverage_status]">{{ covLabel[detail.coverage_status] }}</UBadge>
            <UBadge size="sm" class="ml-1">v{{ detail.version }} · {{ detail.status }}</UBadge>
          </p>
          <p class="muted">来源需求：
            <a v-if="detail.requirement" href="#" class="req-link" :title="detail.requirement"
               @click.prevent="openRequirement(detail)">{{ detail.requirement_title || '查看原文' }}</a>
            <span v-else>手动补充</span>
            <span v-if="detail.requirement" class="block break-all font-mono text-[12.5px]">{{ detail.requirement }}</span></p>
          <h4>业务规则</h4><p style="white-space:pre-wrap">{{ detail.rule || '（未填）' }}</p>
          <h4>边界/异常</h4><p style="white-space:pre-wrap">{{ detail.boundary || '（未填）' }}</p>
          <template v-if="detail.source_excerpt">
            <h4>来源段落</h4><p class="muted" style="white-space:pre-wrap">{{ detail.source_excerpt }}</p>
          </template>
          <template v-if="detail.clarifications">
            <h4>澄清结论</h4><p style="white-space:pre-wrap">{{ detail.clarifications }}</p>
          </template>
          <template v-if="detail.knowledge?.length">
            <h4>关联知识</h4><p>{{ detail.knowledge.join('、') }}</p>
          </template>
          <h4>追溯链（功能用例 → 接口用例）</h4>
          <p v-if="!detail.functional_cases?.length" class="warn-text">未覆盖：还没有功能用例关联本需求点。</p>
          <div v-for="fc in detail.functional_cases" :key="fc.id" class="trace-row">
            <b>{{ fc.id }}</b> {{ fc.title }}（v{{ fc.version }}）
            <UBadge v-if="fc.needs_review" size="sm" color="warning">需复查</UBadge>
            <div class="muted">验证点 {{ fc.verification_points.join('、') || '无' }} →
              接口用例 {{ fc.api_cases.join('、') || '未覆盖' }}</div>
          </div>
          <div style="display:flex;gap:8px;margin-top:24px;flex-wrap:wrap">
            <UButton color="primary" :loading="busy || generatingId === detail.id"
                     :disabled="!!generatingId" @click="generateDraft(detail)">
              {{ detail.coverage_status === 'needs_review' ? '一键修订功能用例草案' : '一键生成功能用例草案' }}
            </UButton>
            <UButton color="neutral" variant="outline" @click="openEdit(detail)">编辑需求点</UButton>
            <UButton v-if="detail.status !== 'deprecated'" color="error" variant="outline"
                     :loading="busy" @click="setDeprecated(detail, true)">废弃</UButton>
            <UButton v-else color="success" variant="outline"
                     :loading="busy" @click="setDeprecated(detail, false)">恢复</UButton>
          </div>
        </template>
      </template>
    </USlideover>

    <!-- 需求原文抽屉 -->
    <USlideover v-model:open="reqOpen" side="right"
                :ui="{ overlay: 'z-[60]', content: 'z-[60] w-[min(880px,94vw)] !max-w-[min(880px,94vw)]' }">
      <template #content>
        <div class="flex h-full min-h-0 flex-col bg-white">
          <div class="flex items-start gap-3 border-b border-[#d9d9df] px-6 py-4">
            <p class="min-w-0 flex-1 font-semibold leading-snug">{{ reqDetail?.title || '需求原文' }}</p>
            <UButton color="neutral" variant="ghost" icon="i-lucide-x" aria-label="关闭"
                     @click="reqOpen = false" />
          </div>
          <div class="min-h-0 flex-1 overflow-y-auto px-6 py-5">
            <p v-if="reqLoading" class="muted">加载中…</p>
            <div v-else-if="reqDetail" class="md-body" v-html="reqHtml" />
          </div>
        </div>
      </template>
    </USlideover>

    <UModal v-model:open="showForm" :title="form.id ? '编辑需求点 ' + form.id : '新增需求点（途中补充）'"
            :ui="{ content: 'w-[min(560px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-3">
          <UAlert v-if="form.id" color="warning" variant="subtle"
                  title="改业务规则/边界后，关联功能用例会标记需复查" />
          <UFormField label="标题" required><UInput class="w-full" v-model="form.title" /></UFormField>
          <UFormField label="业务规则" required>
            <UTextarea class="w-full" v-model="form.rule" :rows="3" placeholder="一条可独立验证的业务规则" />
          </UFormField>
          <UFormField label="边界/异常">
            <UTextarea class="w-full" v-model="form.boundary" :rows="2" placeholder="边界值、异常流、拒绝口径" />
          </UFormField>
          <UFormField label="来源需求文件">
            <UInput class="w-full" v-model="form.requirement" placeholder="requirements/xxx.md（可空）" />
          </UFormField>
          <UFormField v-if="form.id" label="状态">
            <USelect class="w-full" v-model="form.status"
                     :items="[{ label: 'active', value: 'active' }, { label: 'deprecated', value: 'deprecated' }]" />
          </UFormField>
        </div>
      </template>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px;width:100%">
          <UButton color="neutral" variant="outline" @click="showForm = false">取消</UButton>
          <UButton color="primary" :loading="busy" @click="save">{{ form.id ? '保存' : '创建（未覆盖）' }}</UButton>
        </div>
      </template>
    </UModal>

    <UModal v-model:open="showSuggest" title="AI 补点（补充需求拆候选点）" :ui="{ content: 'w-[min(640px,calc(100vw-32px))] max-w-none' }">
      <template #body>
        <div class="flex flex-col gap-3">
          <UFormField label="补充需求" required>
            <UTextarea class="w-full" v-model="suggestText" :rows="4"
                       placeholder="粘贴途中补充的需求文字，AI 拆成候选需求点，逐条确认创建" />
          </UFormField>
          <!-- 失败绝不静默：弹窗内显式报错（后端 detail={message,code,retryable}）+ 重试按钮 -->
          <UAlert v-if="suggestError" color="error" variant="subtle" icon="i-lucide-circle-alert"
                  data-testid="suggest-error"
                  title="AI 补点失败" :description="suggestError.message">
            <template #actions>
              <UButton v-if="suggestError.retryable" color="error" variant="solid" size="sm"
                       icon="i-lucide-rotate-cw" :loading="busy" :disabled="!suggestText.trim()"
                       data-testid="suggest-retry" @click="suggest">重试拆点</UButton>
            </template>
          </UAlert>
          <div v-for="(r, i) in suggestions" :key="i" class="trace-row">
            <b>{{ r.title }}</b>
            <UBadge v-if="r.duplicate" size="sm" color="warning">与已有需求点重名</UBadge>
            <div class="muted">{{ r.rule }}<span v-if="r.boundary">；边界：{{ r.boundary }}</span></div>
            <UButton size="xs" color="success" variant="outline" :loading="busy"
                     @click="createFromSuggestion(r, i)">创建此需求点</UButton>
          </div>
        </div>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="outline" @click="showSuggest = false">取消</UButton>
          <UButton color="primary" variant="solid" :loading="busy" :disabled="!suggestText.trim()" @click="suggest">拆点</UButton>
        </div>
      </template>
    </UModal>
  </template>
</template>
<script setup>
import { ref, h, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { badge, space, btn } from '../render'
import { api } from '../api'
import { message, errText, confirm } from '../ui'
import { renderMarkdown } from '../markdown'
import ListPager from '../components/ListPager.vue'
const props = defineProps({ pid: Number })
const route = useRoute(), router = useRouter()
const rows = ref([]), summary = ref({}), detail = ref(null), show = ref(false), loading = ref(true)
const keyword = ref(String(route.query.keyword || '')), page = ref(1), pageSize = ref(50), total = ref(0), allTotal = ref(0)
let kwTimer = null
function onKeyword() { clearTimeout(kwTimer); kwTimer = setTimeout(() => { page.value = 1; load() }, 300) }
const showForm = ref(false), showSuggest = ref(false), busy = ref(false), generatingId = ref(null)
const expanded = ref({})
const form = ref({}), suggestText = ref(''), suggestions = ref([]), suggestError = ref(null)
const covLabel = { covered: '已覆盖', uncovered: '未覆盖', needs_review: '需复查', deprecated: '已废弃' }
const covType = { covered: 'success', uncovered: 'warning', needs_review: 'warning', deprecated: 'neutral' }
const reqOpen = ref(false), reqLoading = ref(false), reqDetail = ref(null)
const reqHtml = computed(() => renderMarkdown(reqDetail.value?.content || ''))
async function openRequirement(row) {
  if (!row.requirement) return
  reqOpen.value = true; reqLoading.value = true; reqDetail.value = null
  try { reqDetail.value = await api.requirementDetail(props.pid, row.requirement) }
  catch (e) { message.error(errText(e)); reqOpen.value = false }
  reqLoading.value = false
}
const dash = () => h('span', { class: 'muted' }, '—')
const columns = [
  { id: 'expand', header: '', cell: ({ row }) =>
      btn(row.getIsExpanded() ? '收起' : '展开',
          { onClick: () => row.toggleExpanded() }) },
  { accessorKey: 'id', header: '编号' },
  { accessorKey: 'title', header: '需求点',
    cell: ({ row }) => h('span', { class: 'block max-w-[136px] truncate', title: row.original.title }, row.original.title) },
  { id: 'rule', header: '业务规则 / 边界', cell: ({ row }) => {
      const text = [row.original.rule, row.original.boundary && ('边界：' + row.original.boundary)]
        .filter(Boolean).join(' ')
      return text
        ? h('span', { class: 'line-clamp-2 w-[196px] max-w-[196px] whitespace-normal break-words leading-[1.55] text-[#3a3a3c]', title: text }, text)
        : h('span', { class: 'muted' }, '未填，点「展开规则」或编辑补充')
    } },
  { id: 'cov', header: '覆盖状态', cell: ({ row }) =>
      badge(covType[row.original.coverage_status], covLabel[row.original.coverage_status]) },
  { id: 'fc', header: '功能用例', cell: ({ row }) => row.original.functional_cases.length
      ? space(row.original.functional_cases.map(fc => badge(fc.needs_review ? 'warning' : 'success', fc.id)))
      : dash() },
  { id: 'ac', header: '接口用例', cell: ({ row }) => row.original.api_cases.length
      ? space(row.original.api_cases.map(id => badge('neutral', id))) : dash() },
  { id: 'req', header: '来源需求', cell: ({ row }) => row.original.requirement
      ? h('a', { href: '#', class: 'req-link block max-w-[96px] truncate',
                 title: row.original.requirement,  // 悬浮显示完整 Git 路径，点击直达原文
                 onClick: (e) => { e.preventDefault(); e.stopPropagation(); openRequirement(row.original) } },
          row.original.requirement_title || '查看原文')
      : h('span', { class: 'muted' }, '手动补充') },
  { id: 'act', header: '操作', meta: { class: { th: 'w-[152px]', td: 'w-[152px]' } }, cell: ({ row }) => h('div',
      { class: 'flex w-[144px] flex-wrap items-center gap-1' }, [
      btn('详情', { onClick: () => open(row.original) }),
      btn(row.original.coverage_status === 'needs_review' ? '修订草案' : '生成草案',
          { color: 'primary', loading: generatingId.value === row.original.id,
            disabled: !!generatingId.value || busy.value,
            onClick: () => generateDraft(row.original) }),
      btn('编辑', { onClick: () => openEdit(row.original) }),
      row.original.status === 'deprecated'
        ? btn('恢复', { color: 'success', onClick: () => setDeprecated(row.original, false) })
        : btn('废弃', { color: 'error', onClick: () => setDeprecated(row.original, true) }),
    ]) },
]
async function load() {
  if (!props.pid) return
  loading.value = true
  try {
    const r = await api.requirementPoints(props.pid, {
      keyword: keyword.value.trim(), page: page.value, page_size: pageSize.value })
    rows.value = r.points; summary.value = r.summary  // summary 全量口径
    total.value = r.total; allTotal.value = r.all_total; page.value = r.page
    if (detail.value) detail.value = rows.value.find(x => x.id === detail.value.id) || detail.value
  } finally { loading.value = false }
}
function open(row) { detail.value = row; show.value = true }
function openCreate() {
  form.value = { title: '', rule: '', boundary: '', requirement: '' }
  showForm.value = true
}
function openEdit(row) {
  form.value = { id: row.id, base_hash: row.content_hash, title: row.title, rule: row.rule,
                 boundary: row.boundary, requirement: row.requirement, status: row.status }
  showForm.value = true
}
async function save() {
  busy.value = true
  try {
    if (form.value.id) {
      const r = await api.updateRequirementPoint(props.pid, form.value.id, form.value)
      message.success(r.created_impacts?.length
        ? `已保存，${r.created_impacts.length} 条关联功能用例标记需复查` : '已保存')
    } else {
      const r = await api.createRequirementPoint(props.pid, form.value)
      message.success(`需求点 ${r.id} 已创建（未覆盖）`)
    }
    showForm.value = false; await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
function openSuggest() { suggestError.value = null; showSuggest.value = true }
async function suggest() {
  busy.value = true; suggestError.value = null
  try {
    suggestions.value = (await api.suggestRequirementPoints(props.pid, suggestText.value)).points
  } catch (e) {
    // 后端结构化错误 detail={message,code,retryable}；非结构化（网络断/422 字符串）也兜底显示+可重试
    const d = e.response?.data?.detail
    suggestError.value = {
      message: errText(e) || 'AI 补点失败，请重试',
      code: (d && typeof d === 'object' && d.code) || '',
      retryable: !(d && typeof d === 'object') || d.retryable !== false,
    }
    message.error(suggestError.value.message)
  }
  busy.value = false
}
async function createFromSuggestion(r, i) {
  busy.value = true
  try {
    const created = await api.createRequirementPoint(props.pid, r)
    message.success(`需求点 ${created.id} 已创建（未覆盖）`)
    suggestions.value.splice(i, 1); await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
async function generateDraft(row) {
  if (generatingId.value || busy.value) return
  generatingId.value = row.id
  try {
    const r = await api.generateRequirementPointDraft(props.pid, row.id)
    if (r.draft) {
      message.success(`已${r.action}草案 ${r.draft.target_asset_id}，跳到对话采纳`)
    } else if (r.reused) {
      message.info(`需求点 ${row.id} 已有生成任务进行中，正在跳转至对话查看进度`)
    } else {
      message.success(`已开始为 ${row.id} ${r.action}功能用例草案，正在跳转至对话查看进度`)
    }
    router.push({ path: '/chat', query: { cid: String(r.conversation_id) } })
  } catch (e) { message.error(errText(e)) }
  generatingId.value = null
}
async function setDeprecated(row, deprecated) {
  if (deprecated) {
    try {
      await confirm(`废弃需求点 ${row.id}「${row.title}」？废弃后不再计入覆盖统计，关联功能用例保留，可随时恢复。`,
                    '废弃需求点')
    } catch { return }
  }
  busy.value = true
  try {
    await api.updateRequirementPoint(props.pid, row.id,
      { status: deprecated ? 'deprecated' : 'active', base_hash: row.content_hash })
    message.success(deprecated ? `需求点 ${row.id} 已废弃` : `需求点 ${row.id} 已恢复`)
    await load()
  } catch (e) { message.error(errText(e)) }
  busy.value = false
}
onUnmounted(() => clearTimeout(kwTimer))
onMounted(load)
</script>
<style scoped>
.trace-row { border: 1px solid #d9d9df; border-radius: 16px; padding: 16px 20px; margin: 12px 0; background: #fff; }
.req-link { color: #0e6b5c; text-decoration: none; }
.req-link:hover { text-decoration: underline; }
.rp-rule-preview {
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden; width: 250px; max-width: 250px; line-height: 1.55; color: #3a3a3c;
  overflow-wrap: anywhere;
}
.rp-expanded {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr));
  gap: 8px 32px; padding: 8px 4px; text-align: left;
}
.rp-expanded h4 { margin: 8px 0 4px; font-size: 13.5px; }
.rp-expanded p { margin: 0; white-space: pre-wrap; line-height: 1.7; }
.rp-expanded-src { grid-column: 1 / -1; }
</style>
