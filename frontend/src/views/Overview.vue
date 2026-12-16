<template>
  <UAlert v-if="!pid" color="neutral" title="请先选择或新建项目" variant="subtle" />
  <div v-else-if="data" class="flex flex-col gap-6">
    <!-- 当前项目（醒目切换，进来先确认在看哪个项目） -->
    <div class="flex flex-wrap items-center gap-3">
      <span class="text-sm text-[#6e6e73]">当前项目</span>
      <USelect :model-value="pid" :items="projectOptions" class="w-56 max-w-full"
               @update:model-value="$emit('update:pid', $event)" />
      <span v-if="data.project.last_activity_at" class="text-[13px] text-[#86868b]">
        最近活动 {{ fmtTime(data.project.last_activity_at) }}</span>
      <span class="flex-1" />
      <UButton color="primary" variant="solid" icon="i-lucide-messages-square"
               @click="$router.push('/chat')">去对话继续</UButton>
    </div>

    <!-- 产出数字卡：点卡跳对应页 -->
    <div class="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
      <button v-for="card in cards" :key="card.label" type="button"
              class="stat-card" @click="$router.push(card.to)">
        <span class="stat-label">{{ card.label }}</span>
        <span class="stat-value">{{ card.value }}</span>
        <span class="stat-hint">{{ card.hint }}</span>
      </button>
    </div>

    <!-- 原始需求：上传 / 多份版本切换查看 -->
    <section class="page-card p-6">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <h3>原始需求</h3>
        <UBadge v-if="data.requirements.length" size="sm" color="neutral" variant="subtle">
          {{ data.requirements.length }} 份</UBadge>
        <span class="text-[13px] text-[#86868b]">支持 .docx / .md / .txt，上传后落盘到需求库，可切换查看每一份</span>
        <span class="flex-1" />
        <input ref="reqFileInput" type="file" accept=".docx,.md,.txt" class="hidden"
               @change="(e) => { uploadRequirement(e.target.files[0]); e.target.value = '' }" />
        <UButton color="primary" variant="outline" icon="i-lucide-upload"
                 :loading="uploadingReq" @click="reqFileInput.click()">上传需求文档</UButton>
      </div>
      <p v-if="!data.requirements.length" class="text-sm text-[#6e6e73]">
        这个项目还没有需求。上传需求文档（.docx/.md/.txt），或去对话页粘贴需求文字，AI 先评审再拆需求点。</p>
      <div v-for="r in data.requirements" :key="r.file_path"
           class="flex flex-wrap items-center gap-3 border-t border-[#ececf0] py-4 first:border-t-0 first:pt-0 last:pb-0">
        <div class="min-w-0 flex-1">
          <p class="font-semibold leading-snug">{{ r.title }}</p>
          <p class="mt-1 break-all font-mono text-[12.5px] text-[#86868b]">{{ r.file_path }}</p>
          <p v-if="r.updated_at" class="mt-1 text-[13px] text-[#6e6e73]">
            更新于 {{ fmtTime(r.updated_at) }}<span v-if="r.size_bytes"> · {{ fmtSize(r.size_bytes) }}</span></p>
          <p v-if="r.clarifications.total" class="mt-1.5 flex flex-wrap gap-1.5">
            <UBadge size="sm" color="neutral" variant="subtle">评审疑问 {{ r.clarifications.total }} 条</UBadge>
            <UBadge v-if="r.clarifications.default_accepted" size="sm" color="success" variant="subtle">
              已采纳默认 {{ r.clarifications.default_accepted }}</UBadge>
            <UBadge v-if="r.clarifications.answered" size="sm" color="success" variant="subtle">
              已回答 {{ r.clarifications.answered }}</UBadge>
            <UBadge v-if="r.clarifications.pending" size="sm" color="warning" variant="subtle">
              待业务确认 {{ r.clarifications.pending }}</UBadge>
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <UButton color="neutral" variant="outline" icon="i-lucide-file-text"
                   @click="openRequirement(r)">查看原文</UButton>
          <UButton color="neutral" variant="ghost" icon="i-lucide-messages-square"
                   @click="goChatGenerate(r)">去对话生成</UButton>
        </div>
      </div>
    </section>

    <!-- 评审疑问处理状态 -->
    <section v-if="data.clarifications.total" class="page-card p-6">
      <div class="mb-1 flex flex-wrap items-center gap-2">
        <h3>需求评审疑问</h3>
        <UBadge size="sm" color="neutral" variant="subtle">共 {{ data.clarifications.total }} 条</UBadge>
        <UBadge v-if="data.clarifications.default_accepted" size="sm" color="success" variant="subtle">
          已采纳默认 {{ data.clarifications.default_accepted }}</UBadge>
        <UBadge v-if="data.clarifications.answered" size="sm" color="success" variant="subtle">
          已回答 {{ data.clarifications.answered }}</UBadge>
        <UBadge v-if="data.clarifications.pending" size="sm" color="warning" variant="subtle">
          待业务确认 {{ data.clarifications.pending }}</UBadge>
      </div>
      <p class="mb-4 text-[13px] text-[#6e6e73]">
        评审时逐条确认的口径，结论写回需求文件末尾的「澄清记录」；待业务确认的没有编造答案，确认后到对话里补充。</p>

      <template v-if="pendingQuestions.length">
        <h4 class="q-group-title">待业务确认（{{ pendingQuestions.length }}）</h4>
        <div v-for="q in pendingQuestions" :key="q.file + q.id" class="q-row">
          <UBadge size="sm" :color="sevColor(q.severity)" variant="subtle">
            {{ q.id }}<template v-if="q.severity_label"> · {{ q.severity_label }}</template></UBadge>
          <div class="min-w-0">
            <p class="leading-snug">{{ q.question }}</p>
            <p v-if="q.resolution" class="mt-0.5 text-[13px] leading-relaxed text-[#6e6e73]">{{ q.resolution }}</p>
          </div>
        </div>
      </template>

      <template v-if="settledQuestions.length">
        <button type="button" class="q-toggle" @click="showSettled = !showSettled">
          <UIcon :name="showSettled ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="size-4" />
          已处理（{{ settledQuestions.length }}）：已采纳默认 / 已回答
        </button>
        <template v-if="showSettled">
          <div v-for="q in settledQuestions" :key="q.file + q.id" class="q-row">
            <UBadge size="sm" color="success" variant="subtle">{{ q.id }} · {{ q.status_label }}</UBadge>
            <div class="min-w-0">
              <p class="leading-snug">{{ q.question }}</p>
              <p v-if="q.resolution" class="mt-0.5 text-[13px] leading-relaxed text-[#6e6e73]">{{ q.resolution }}</p>
            </div>
          </div>
        </template>
      </template>
    </section>

    <!-- 主对话入口 -->
    <section v-if="data.main_conversation" class="page-card flex flex-wrap items-center gap-3 p-6">
      <div class="min-w-0 flex-1">
        <p class="flex flex-wrap items-center gap-2">
          <span class="font-semibold">主对话</span>
          <UBadge size="sm" color="primary" variant="subtle">{{ data.main_conversation.message_count }} 条消息</UBadge>
          <span v-if="data.counts.conversations > 1" class="text-[13px] text-[#86868b]">
            共 {{ data.counts.conversations }} 个会话，逐需求点补齐的在对话页折叠分组</span>
        </p>
        <p class="mt-1 truncate text-[13px] text-[#6e6e73]">{{ data.main_conversation.title }}</p>
      </div>
      <UButton color="neutral" variant="outline" @click="$router.push('/chat')">打开主对话</UButton>
    </section>

    <!-- 需求点没覆盖到的 -->
    <section v-if="data.rp_coverage.uncovered.length" class="page-card p-6">
      <h3 class="mb-3">还没生成能用例的需求点（{{ data.rp_coverage.uncovered.length }}）</h3>
      <p class="flex flex-wrap gap-1.5">
        <UBadge v-for="r in data.rp_coverage.uncovered" :key="r.id" size="sm"
                color="warning" variant="subtle">{{ r.id }} {{ r.title }}</UBadge>
      </p>
    </section>
  </div>
  <p v-else class="muted">加载中…</p>

  <!-- 需求原文抽屉 -->
  <USlideover v-model:open="reqOpen" side="right"
              :ui="{ overlay: 'z-[60]', content: 'z-[60] w-[min(880px,94vw)] max-w-[94vw]' }">
    <template #content>
      <div class="flex h-full min-h-0 flex-col bg-white">
        <div class="flex items-start gap-3 border-b border-[#e8e8ed] px-6 py-4">
          <div class="min-w-0 flex-1">
            <p class="font-semibold leading-snug">{{ reqDetail?.title || '需求原文' }}</p>
            <p v-if="reqDetail" class="mt-1 break-all font-mono text-[12.5px] text-[#86868b]">
              {{ reqDetail.file_path }}<span v-if="reqDetail.updated_at"> · 更新于 {{ fmtTime(reqDetail.updated_at) }}</span></p>
            <div v-if="data && data.requirements.length > 1" class="mt-3 flex flex-wrap items-center gap-2">
              <span class="text-[13px] text-[#6e6e73]">切换版本</span>
              <USelect :model-value="reqFile" :items="reqOptions" class="w-80 max-w-full"
                       @update:model-value="switchRequirement" />
              <UButton color="neutral" variant="outline" size="sm" :disabled="!prevReq"
                       @click="prevReq && switchRequirement(prevReq.file_path)">上一份</UButton>
              <UButton color="neutral" variant="outline" size="sm" :disabled="!nextReq"
                       @click="nextReq && switchRequirement(nextReq.file_path)">下一份</UButton>
            </div>
          </div>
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
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { message, errText } from '../ui'
import { renderMarkdown } from '../markdown'

const props = defineProps({ pid: Number })
defineEmits(['update:pid'])
const data = ref(null), projects = ref([]), showSettled = ref(false)
const reqOpen = ref(false), reqLoading = ref(false), reqDetail = ref(null)
const reqFile = ref(''), reqFileInput = ref(null), uploadingReq = ref(false)
const router = useRouter()

const projectOptions = computed(() => projects.value.map(p => ({ label: p.name, value: p.id })))
const cards = computed(() => {
  if (!data.value) return []
  const c = data.value.counts, rp = data.value.rp_coverage, vp = data.value.vp_coverage
  return [
    { label: '需求点', value: c.requirement_points, to: '/requirement-points',
      hint: rp.total ? `功能用例覆盖 ${rp.covered}/${rp.total}（${rp.percent}%）` : '还没拆需求点' },
    { label: '功能用例', value: c.functional_cases, to: '/functional-cases',
      hint: c.functional_cases ? '点开看用例与验证点' : '还没生成' },
    { label: '验证点', value: c.verification_points, to: '/functional-cases',
      hint: vp.total ? `接口用例已覆盖 ${vp.synced}/${vp.total}` : '随功能用例生成' },
    { label: '接口用例', value: c.api_cases, to: '/api-cases',
      hint: c.api_cases ? '点开看步骤与执行' : '还没生成，下一步' },
    { label: '接口库', value: c.contracts, to: '/contracts',
      hint: c.contracts ? '已同步的接口' : '还没同步接口文档' },
    { label: '知识库', value: c.knowledge, to: '/knowledge',
      hint: c.knowledge ? '澄清结论与业务知识' : '还没有条目' },
  ]
})
const allQuestions = computed(() => (data.value?.requirements || [])
  .flatMap(r => r.clarifications.items.map(q => ({ ...q, file: r.file_path }))))
const pendingQuestions = computed(() => allQuestions.value.filter(q => q.status === 'pending'))
const settledQuestions = computed(() => allQuestions.value.filter(q => q.status !== 'pending'))
const reqHtml = computed(() => renderMarkdown(reqDetail.value?.content || ''))
const reqOptions = computed(() => (data.value?.requirements || [])
  .map(r => ({ label: `${r.title}（${r.file_path}）`, value: r.file_path })))
const reqIndex = computed(() => (data.value?.requirements || [])
  .findIndex(r => r.file_path === reqFile.value))
const prevReq = computed(() => reqIndex.value > 0 ? data.value.requirements[reqIndex.value - 1] : null)
const nextReq = computed(() => reqIndex.value >= 0 && reqIndex.value < (data.value?.requirements.length || 0) - 1
  ? data.value.requirements[reqIndex.value + 1] : null)
function fmtSize(n) { return n < 1024 ? n + ' B' : (n / 1024).toFixed(1) + ' KB' }

function sevColor(s) { return { high: 'error', medium: 'warning', low: 'neutral' }[s] || 'neutral' }
function fmtTime(iso) {
  const d = new Date(iso)
  return isNaN(d) ? '' : d.toLocaleString('zh-CN', { hour12: false, month: 'numeric',
    day: 'numeric', hour: '2-digit', minute: '2-digit' })
}
async function openRequirement(r) {
  reqFile.value = r.file_path
  reqOpen.value = true; reqLoading.value = true; reqDetail.value = null
  try { reqDetail.value = await api.requirementDetail(props.pid, r.file_path) }
  catch (e) { message.error(errText(e)); reqOpen.value = false }
  reqLoading.value = false
}
async function switchRequirement(file) {
  if (!file || file === reqFile.value) return
  await openRequirement({ file_path: file })
}
function goChatGenerate(r) {
  router.push({ path: '/chat',
    query: { prefill: `根据需求文件 ${r.file_path} 生成功能用例` } })
}
async function uploadRequirement(file) {
  if (!file) return
  if (!/\.(docx|md|txt)$/i.test(file.name)) {
    message.error('只支持 .docx / .md / .txt 需求文档'); return
  }
  uploadingReq.value = true
  try {
    const r = await api.uploadRequirement(props.pid, file)
    message.success(`需求已落盘 ${r.file_path}`)
    await load()
    const saved = data.value.requirements.find(x => x.file_path === r.file_path)
    if (saved) await openRequirement(saved)
  } catch (e) { message.error(errText(e)) }
  uploadingReq.value = false
}
async function load() {
  ;[data.value, projects.value] = await Promise.all([api.overview(props.pid), api.projects()])
}
onMounted(async () => { if (props.pid) await load() })
</script>

<style scoped>
.stat-card {
  display: flex; flex-direction: column; align-items: flex-start; gap: 2px;
  background: #fff; border: 1px solid #e8e8ed; border-radius: 16px;
  padding: 16px; text-align: left; cursor: pointer; min-width: 0;
}
.stat-card:hover { border-color: #0e6b5c; }
.stat-label { font-size: 13px; color: #6e6e73; }
.stat-value { font-size: 32px; font-weight: 600; line-height: 1.15; letter-spacing: -0.03em; color: #111111; }
.stat-hint { font-size: 12.5px; color: #86868b; line-height: 1.4; }
.q-group-title { margin: 8px 0 4px; font-size: 14px; }
.q-row {
  display: flex; gap: 10px; align-items: flex-start;
  padding: 10px 0; border-top: 1px solid #ececf0;
}
.q-row:first-of-type { border-top: 0; }
.q-toggle {
  display: flex; align-items: center; gap: 6px; margin-top: 12px;
  font-size: 14px; font-weight: 600; color: #111111; cursor: pointer;
  background: none; border: 0; padding: 4px 0;
}
.q-toggle:hover { color: #0e6b5c; }

/* 需求原文 markdown */
.md-body { font-size: 14px; line-height: 1.7; overflow-wrap: anywhere; }
.md-body :deep(h2) { font-size: 20px; font-weight: 600; letter-spacing: -0.02em; margin: 4px 0 12px; }
.md-body :deep(h3) { font-size: 16px; margin: 24px 0 8px; }
.md-body :deep(h4), .md-body :deep(h5), .md-body :deep(h6) { font-size: 14px; margin: 16px 0 6px; }
.md-body :deep(p) { margin: 8px 0; }
.md-body :deep(ul), .md-body :deep(ol) { margin: 8px 0; padding-left: 20px; }
.md-body :deep(ul) { list-style: disc; }
.md-body :deep(ol) { list-style: decimal; }
.md-body :deep(li) { margin: 4px 0; }
.md-body :deep(li.md-sub) { margin-left: 16px; color: #3a3a3c; }
.md-body :deep(code) {
  font-family: var(--font-mono); font-size: 12.5px;
  background: #f5f5f7; border-radius: 6px; padding: 1px 5px;
}
.md-body :deep(pre) {
  background: #f5f5f7; border-radius: 10px; padding: 12px 16px;
  overflow-x: auto; margin: 12px 0;
}
.md-body :deep(blockquote) {
  border-left: 2px solid #d2d2d7; padding-left: 12px; color: #6e6e73; margin: 12px 0;
}
.md-body :deep(hr) { border: 0; border-top: 1px solid #ececf0; margin: 20px 0; }
.md-body :deep(a) { color: #0e6b5c; }
.md-body :deep(.md-table-wrap) { overflow-x: auto; margin: 12px 0; border: 1px solid #e8e8ed; border-radius: 10px; }
.md-body :deep(table) { border-collapse: collapse; width: 100%; font-size: 13px; line-height: 1.55; }
.md-body :deep(th), .md-body :deep(td) {
  border-top: 1px solid #ececf0; padding: 8px 12px; text-align: left; vertical-align: top;
  min-width: 96px;
}
.md-body :deep(thead th) { background: #f5f5f7; font-weight: 600; border-top: 0; white-space: nowrap; }
</style>
