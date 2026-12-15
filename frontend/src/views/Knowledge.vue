<template>
  <n-alert v-if="!pid" type="info" title="请先选择或新建项目" />
  <template v-else>
    <div class="toolbar">
      <n-input v-model:value="query" placeholder="检索知识（只返回 active，带出处）"
               style="width:300px;max-width:70vw" @keyup.enter="search" />
      <n-button @click="search">检索</n-button>
      <n-select v-model:value="statusFilter" style="width:150px" :options="statusOptions"
                @update:value="load" />
      <span class="spacer" />
      <n-button @click="extract">契约码值提取</n-button>
      <n-button type="primary" @click="openCreate">人工编写知识</n-button>
    </div>

    <n-alert v-if="hits.length" type="success" title="检索命中（带出处）" style="margin-bottom:14px">
      <p v-for="(h, i) in hits" :key="i" style="margin:4px 0">
        {{ h.paragraph }}
        <n-tag size="small" :bordered="false">{{ h.kb_id }} · {{ h.file }} · {{ h.effective_date }}</n-tag>
      </p>
    </n-alert>

    <n-card v-if="pendingConflicts.length" size="small" class="conflict-card"
            :title="`冲突待确认（${pendingConflicts.length}）— 不自行选边，用户裁决后生成知识草案`">
      <div v-for="c in pendingConflicts" :key="c.id" style="margin-bottom:14px">
        <p><b>{{ c.topic }}</b></p>
        <p>新口径：{{ c.new_claim }} <n-tag size="small" :bordered="false">{{ c.new_source }}</n-tag></p>
        <p>旧口径：{{ c.existing_claim }} <n-tag size="small" :bordered="false">{{ c.existing_source }}</n-tag></p>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <n-input v-model:value="rulings[c.id]" style="flex:1;min-width:220px"
                   placeholder="裁决结论，如：以新口径为准，资金不足拒绝下单不做部分冻结" />
          <n-button type="primary" @click="rule(c)">裁决生成草案</n-button>
          <n-button @click="dismiss(c)">忽略</n-button>
        </div>
      </div>
    </n-card>

    <n-alert v-if="conflictLines.length" type="warning"
             :title="`CONFLICT 标注聚合（${conflictLines.length}）`" style="margin-bottom:14px">
      <p v-for="(l, i) in conflictLines" :key="i" style="margin:4px 0">
        <n-tag size="small" type="warning" :bordered="false">{{ l.kb_id }}</n-tag> {{ l.line }}
      </p>
    </n-alert>

    <div v-if="pendingDrafts.length" style="margin-bottom:14px">
      <h4>待采纳知识草案（六来源：需求蒸馏/冲突裁决/对话沉淀/契约提取/失败教训/人工）</h4>
      <DraftCard v-for="d in pendingDrafts" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
    </div>

    <n-data-table :columns="columns" :data="rows" :row-key="r => r.id" :row-props="rowProps"
                  :bordered="false" class="page-card" :scroll-x="880" />

    <n-drawer v-model:show="show" width="min(640px,92vw)">
      <n-drawer-content :title="detail ? detail.id + ' ' + detail.title : ''" closable>
        <template v-if="detail">
          <p>来源 {{ sourceLabels[detail.source_type] }} · {{ detail.source_ref }} ·
             生效 {{ detail.effective_date }} · 状态 {{ detail.status }} · 文件 {{ detail.file }}</p>
          <pre class="mono kb-content">{{ detail.content }}</pre>
          <n-button type="primary" @click="openEdit">编辑生成修订草案</n-button>
        </template>
      </n-drawer-content>
    </n-drawer>

    <n-modal v-model:show="showForm" preset="card"
             :title="form.kb_id ? '编辑知识（生成修订草案）' : '人工编写知识（生成草案）'"
             style="width:min(640px,94vw)">
      <n-form label-placement="left" label-width="90">
        <n-form-item label="标题"><n-input v-model:value="form.title" /></n-form-item>
        <n-form-item label="正文">
          <n-input v-model:value="form.content" type="textarea" :rows="8"
                   placeholder="写清业务规则与出处，如：委托状态已报→部成→已成，撤单后为已撤" />
        </n-form-item>
        <n-form-item label="来源出处">
          <n-input v-model:value="form.source_ref" placeholder="如 业务手册/监管规则摘录" />
        </n-form-item>
      </n-form>
      <template #footer>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <n-button @click="showForm = false">取消</n-button>
          <n-button type="primary" :loading="busy" @click="save">生成草案</n-button>
        </div>
      </template>
    </n-modal>
  </template>
</template>
<script setup>
import { ref, computed, h, onMounted } from 'vue'
import { NAlert, NInput, NButton, NSelect, NCard, NTag, NDataTable, NDrawer,
         NDrawerContent, NModal, NForm, NFormItem, NSpace } from 'naive-ui'
import { message, errText } from '../ui'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), conflicts = ref([]), conflictLines = ref([]), pendingDrafts = ref([])
const sourceLabels = ref({}), query = ref(''), hits = ref([]), statusFilter = ref('')
const detail = ref(null), show = ref(false), showForm = ref(false), busy = ref(false)
const form = ref({}), rulings = ref({}), refreshKey = ref(0)
const pendingConflicts = computed(() => conflicts.value.filter(c => c.status === 'pending'))
const statusOptions = [
  { label: '全部状态', value: '' },
  { label: 'active 生效', value: 'active' },
  { label: 'conflict 冲突中', value: 'conflict' },
  { label: 'deprecated 已废弃', value: 'deprecated' },
]
const columns = [
  { title: '编号', key: 'id', width: 100 },
  { title: '标题', key: 'title' },
  { title: '来源', key: 'source', width: 200, render: (row) => h(NSpace, { size: 6, align: 'center' },
      { default: () => [
        h(NTag, { size: 'small', bordered: false },
          { default: () => sourceLabels.value[row.source_type] || row.source_type }),
        h('span', { class: 'muted' }, row.source_ref) ] }) },
  { title: '生效日期', key: 'effective_date', width: 110 },
  { title: '状态', key: 'status', width: 150, render: (row) => h(NSpace, { size: 4 }, { default: () => [
      h(NTag, { size: 'small', bordered: false,
        type: { active: 'success', conflict: 'warning', deprecated: 'default' }[row.status] },
        { default: () => row.status }),
      row.conflict_lines?.length
        ? h(NTag, { size: 'small', type: 'error', bordered: false }, { default: () => 'CONFLICT' })
        : null ] }) },
  { title: '取代', key: 'supersedes', width: 140,
    render: (row) => row.supersedes?.join(', ') || '-' },
]
const rowProps = (row) => ({ style: 'cursor:pointer', onClick: () => open(row) })

async function load() {
  if (!props.pid) return
  const kb = await api.knowledge(props.pid, statusFilter.value)
  rows.value = kb.items; conflictLines.value = kb.conflict_lines; sourceLabels.value = kb.source_labels
  conflicts.value = await api.conflicts(props.pid)
  pendingDrafts.value = await api.drafts(props.pid, 'knowledge', 'pending')
  refreshKey.value++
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
  try {
    await api.contractExtract(props.pid)
    message.success('契约码值提取草案已生成'); await load()
  } catch (e) { message.error(errText(e)) }
}
async function rule(c) {
  if (!rulings.value[c.id]) return message.warning('先写裁决结论')
  try {
    await api.ruleConflict(c.id, rulings.value[c.id])
    message.success('裁决草案已生成，采纳后旧条目 deprecated'); await load()
  } catch (e) { message.error(errText(e)) }
}
async function dismiss(c) { await api.dismissConflict(c.id); await load() }
onMounted(load)
</script>
<style scoped>
.conflict-card { margin-bottom: 14px; border: 1px solid #e3c58f; border-left: 4px solid #c47b12;
  border-radius: 14px; }
.kb-content { background: #f2f6f4; padding: 12px; border-radius: 10px; }
</style>
