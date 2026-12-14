<template>
  <el-alert v-if="!pid" title="请先选择或新建项目" type="info" />
  <template v-else>
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
      <el-input v-model="query" placeholder="检索知识（只返回 active，带出处）" style="width:300px"
                @keyup.enter="search" />
      <el-button @click="search">检索</el-button>
      <el-select v-model="statusFilter" style="width:140px" @change="load">
        <el-option label="全部状态" value="" />
        <el-option label="active 生效" value="active" />
        <el-option label="conflict 冲突中" value="conflict" />
        <el-option label="deprecated 已废弃" value="deprecated" />
      </el-select>
      <span style="flex:1" />
      <el-button @click="extract">契约码值提取</el-button>
      <el-button type="primary" @click="openCreate">人工编写知识</el-button>
    </div>

    <el-alert v-if="hits.length" type="success" :closable="false" style="margin-bottom:12px">
      <template #title>检索命中（带出处）</template>
      <p v-for="(h, i) in hits" :key="i" style="margin:4px 0">
        {{ h.paragraph }} <el-tag size="small">{{ h.kb_id }} · {{ h.file }} · {{ h.effective_date }}</el-tag>
      </p>
    </el-alert>

    <el-card v-if="pendingConflicts.length" shadow="never" style="margin-bottom:12px;border-color:#e6a23c">
      <template #header><strong>冲突待确认（{{ pendingConflicts.length }}）— 不自行选边，用户裁决后生成知识草案</strong></template>
      <div v-for="c in pendingConflicts" :key="c.id" style="margin-bottom:14px">
        <p><b>{{ c.topic }}</b></p>
        <p>新口径：{{ c.new_claim }} <el-tag size="small" type="info">{{ c.new_source }}</el-tag></p>
        <p>旧口径：{{ c.existing_claim }} <el-tag size="small" type="info">{{ c.existing_source }}</el-tag></p>
        <div style="display:flex;gap:8px">
          <el-input v-model="rulings[c.id]" placeholder="裁决结论，如：以新口径为准，资金不足拒绝下单不做部分冻结" style="flex:1" />
          <el-button type="primary" @click="rule(c)">裁决生成草案</el-button>
          <el-button @click="dismiss(c)">忽略</el-button>
        </div>
      </div>
    </el-card>

    <el-alert v-if="conflictLines.length" type="warning" :closable="false" style="margin-bottom:12px">
      <template #title>CONFLICT 标注聚合（{{ conflictLines.length }}）</template>
      <p v-for="(l, i) in conflictLines" :key="i" style="margin:4px 0">
        <el-tag size="small" type="warning">{{ l.kb_id }}</el-tag> {{ l.line }}
      </p>
    </el-alert>

    <div v-if="pendingDrafts.length" style="margin-bottom:12px">
      <h4>待采纳知识草案（六来源：需求蒸馏/冲突裁决/对话沉淀/契约提取/失败教训/人工）</h4>
      <DraftCard v-for="d in pendingDrafts" :key="d.id" :draft-id="d.id"
                 :refresh-key="refreshKey" @changed="load" />
    </div>

    <el-table :data="rows" @row-click="open" style="cursor:pointer">
      <el-table-column prop="id" label="编号" width="100" />
      <el-table-column prop="title" label="标题" />
      <el-table-column label="来源" width="170">
        <template #default="{ row }">
          <el-tag size="small">{{ sourceLabels[row.source_type] || row.source_type }}</el-tag>
          <span style="margin-left:6px;color:#909399">{{ row.source_ref }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="effective_date" label="生效日期" width="110" />
      <el-table-column label="状态" width="120">
        <template #default="{ row }">
          <el-tag size="small" :type="{ active: 'success', conflict: 'warning', deprecated: 'info' }[row.status]">
            {{ row.status }}</el-tag>
          <el-tag v-if="row.conflict_lines?.length" size="small" type="danger" style="margin-left:4px">CONFLICT</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="取代" width="140">
        <template #default="{ row }">{{ row.supersedes?.join(', ') || '-' }}</template>
      </el-table-column>
    </el-table>

    <el-drawer v-model="show" :title="detail ? detail.id + ' ' + detail.title : ''" size="50%">
      <template v-if="detail">
        <p>来源 {{ sourceLabels[detail.source_type] }} · {{ detail.source_ref }} ·
           生效 {{ detail.effective_date }} · 状态 {{ detail.status }} · 文件 {{ detail.file }}</p>
        <pre class="mono">{{ detail.content }}</pre>
        <el-button type="primary" @click="openEdit">编辑生成修订草案</el-button>
      </template>
    </el-drawer>

    <el-dialog v-model="showForm" :title="form.kb_id ? '编辑知识（生成修订草案）' : '人工编写知识（生成草案）'" width="640px">
      <el-form label-width="90px">
        <el-form-item label="标题"><el-input v-model="form.title" /></el-form-item>
        <el-form-item label="正文">
          <el-input v-model="form.content" type="textarea" :rows="8"
                    placeholder="写清业务规则与出处，如：委托状态已报→部成→已成，撤单后为已撤" />
        </el-form-item>
        <el-form-item label="来源出处"><el-input v-model="form.source_ref" placeholder="如 业务手册/监管规则摘录" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="busy" @click="save">生成草案</el-button>
      </template>
    </el-dialog>
  </template>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import DraftCard from './DraftCard.vue'
const props = defineProps({ pid: Number })
const rows = ref([]), conflicts = ref([]), conflictLines = ref([]), pendingDrafts = ref([])
const sourceLabels = ref({}), query = ref(''), hits = ref([]), statusFilter = ref('')
const detail = ref(null), show = ref(false), showForm = ref(false), busy = ref(false)
const form = ref({}), rulings = ref({}), refreshKey = ref(0)
const pendingConflicts = computed(() => conflicts.value.filter(c => c.status === 'pending'))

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
  if (query.value && !hits.value.length) ElMessage.info('active 知识中未命中')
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
    showForm.value = false; ElMessage.success('知识草案已生成，采纳后落 Git'); await load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
  busy.value = false
}
async function extract() {
  try {
    await api.contractExtract(props.pid)
    ElMessage.success('契约码值提取草案已生成'); await load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
}
async function rule(c) {
  if (!rulings.value[c.id]) return ElMessage.warning('先写裁决结论')
  try {
    await api.ruleConflict(c.id, rulings.value[c.id])
    ElMessage.success('裁决草案已生成，采纳后旧条目 deprecated'); await load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
}
async function dismiss(c) { await api.dismissConflict(c.id); await load() }
onMounted(load)
</script>
<style scoped>
.mono { font-family: monospace; font-size: 13px; white-space: pre-wrap; word-break: break-all;
        background: #f5f7fa; padding: 12px; border-radius: 4px; }
</style>
