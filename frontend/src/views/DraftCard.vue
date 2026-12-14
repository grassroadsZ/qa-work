<template>
  <el-card v-if="draft" shadow="never" style="margin:8px 0;border-color:#d9ecff">
    <template #header>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        <strong>{{ draft.target_asset_id }} {{ draft.payload.title }}</strong>
        <el-tag size="small">{{ { functional_case: '功能用例', api_case: '接口用例', custom_function: '自定义函数', knowledge: '知识条目' }[draft.kind] || draft.kind }}</el-tag>
        <el-tag size="small" :type="draft.gate_result.passed ? 'success' : 'danger'">
          门禁{{ draft.gate_result.passed ? '通过' : draft.gate_result.errors.length + ' 项 Error' }}
        </el-tag>
        <el-tag v-if="draft.gate_result.warnings?.length" size="small" type="warning">
          {{ draft.gate_result.warnings.length }} 项 Warning
        </el-tag>
        <el-tag size="small" :type="draft.review_status === 'failed' ? 'danger' : 'info'">
          审稿 {{ { done: '完成', failed: '失败（不阻塞）', pending: '待审' }[draft.review_status] }}
        </el-tag>
        <el-tag size="small" type="info">{{ draft.model_name }}</el-tag>
        <span style="flex:1" />
        <el-select v-if="draft.versions?.length > 1" v-model="selectedId" size="small" style="width:130px" @change="load">
          <el-option v-for="v in draft.versions" :key="v.id" :label="`v${v.version} ${v.status}`" :value="v.id" />
        </el-select>
        <el-tag size="small" :type="{ pending: 'warning', adopted: 'success', discarded: 'info', superseded: 'info' }[draft.status]">
          {{ { pending: '待采纳', adopted: '已采纳', discarded: '已弃用', superseded: '已被新版替代' }[draft.status] }}
        </el-tag>
      </div>
    </template>

    <el-tabs>
      <el-tab-pane label="内容">
        <template v-if="!editing">
          <template v-if="draft.kind === 'knowledge'">
            <p>
              <el-tag size="small">{{ draft.payload.source_type }}</el-tag>
              <span style="margin-left:6px;color:#909399">出处 {{ draft.payload.source_ref || '-' }} ·
                生效 {{ draft.payload.effective_date }} · 状态 {{ draft.payload.status }}
                <template v-if="draft.payload.supersedes?.length">
                  · 取代 {{ draft.payload.supersedes.join(', ') }}</template></span>
            </p>
            <pre class="mono">{{ draft.payload.content }}</pre>
          </template>
          <template v-else-if="draft.kind === 'functional_case'">
            <p><b>前置条件</b></p>
            <ol><li v-for="p in draft.payload.preconditions" :key="p">{{ p }}</li></ol>
            <p><b>操作步骤</b></p>
            <ol><li v-for="s in draft.payload.steps" :key="s">{{ s }}</li></ol>
            <p><b>验证点</b></p>
            <p v-for="vp in draft.payload.verification_points" :key="vp.id"><b>{{ vp.id }}</b>：{{ vp.expect }}</p>
          </template>
          <pre v-else class="mono">{{ draft.payload_text }}</pre>
        </template>
        <template v-else-if="draft.kind === 'knowledge'">
          <el-form label-width="90px">
            <el-form-item label="标题"><el-input v-model="form.title" /></el-form-item>
            <el-form-item label="正文"><el-input v-model="form.content" type="textarea" :rows="8" /></el-form-item>
            <el-form-item label="出处"><el-input v-model="form.source_ref" /></el-form-item>
          </el-form>
        </template>
        <template v-else-if="draft.kind === 'functional_case'">
          <el-form label-width="90px">
            <el-form-item label="标题"><el-input v-model="form.title" /></el-form-item>
            <el-form-item label="前置条件"><el-input v-model="form.preconditions" type="textarea" :rows="2" placeholder="每行一条" /></el-form-item>
            <el-form-item label="操作步骤"><el-input v-model="form.steps" type="textarea" :rows="2" placeholder="每行一条" /></el-form-item>
            <el-form-item label="验证点"><el-input v-model="form.verification_points" type="textarea" :rows="3" placeholder="每行一条预期" /></el-form-item>
          </el-form>
        </template>
        <el-input v-else v-model="yamlText" type="textarea" :rows="18" class="mono" />
      </el-tab-pane>
      <el-tab-pane :label="`门禁 (${draft.gate_result.items?.length || 0})`">
        <el-alert v-if="draft.gate_result.passed && !draft.gate_result.warnings?.length" title="G1-G11 全部通过" type="success" :closable="false" />
        <p v-for="(i, idx) in draft.gate_result.items" :key="idx">
          <el-tag size="small" :type="i.level === 'error' ? 'danger' : 'warning'">{{ i.gate }}</el-tag> {{ i.message }}
        </p>
        <template v-if="draft.gate_result.heal_history?.length">
          <p><b>自动自愈记录</b></p>
          <p v-for="h in draft.gate_result.heal_history" :key="h.attempt">
            第 {{ h.attempt }} 次：{{ h.errors_before.join('；') }} → {{ h.errors_after.length ? h.errors_after.join('；') : '已修复' }}
          </p>
        </template>
      </el-tab-pane>
      <el-tab-pane :label="`审稿意见 (${draft.findings.length})`">
        <el-alert v-if="draft.review_status === 'failed'" title="审稿失败（重试1次仍失败），不阻塞采纳" type="error" :closable="false" />
        <p v-else-if="!draft.findings.length">reviewer 无意见。</p>
        <p v-for="f in draft.findings" :key="f.id">
          <el-tag size="small">{{ f.category }}</el-tag> <b>{{ f.target }}</b>：{{ f.action }}（{{ f.reason }}）
        </p>
      </el-tab-pane>
      <el-tab-pane v-if="draft.diff" label="与上一版 diff">
        <p v-for="(d, idx) in draft.diff.items" :key="idx">
          <el-tag size="small" :type="{ added: 'success', removed: 'danger', changed: 'warning' }[d.type]">{{ d.type }}</el-tag>
          {{ d.path }}：{{ JSON.stringify(d.before) }} → {{ JSON.stringify(d.after) }}
        </p>
        <pre class="mono">{{ draft.diff.text_diff }}</pre>
      </el-tab-pane>
    </el-tabs>

    <div v-if="draft.status === 'pending'" style="display:flex;gap:8px;margin-top:8px">
      <template v-if="!editing">
        <el-button type="primary" :disabled="!draft.gate_result.passed" @click="adopt">采纳落盘</el-button>
        <el-button @click="startEdit">手动编辑</el-button>
        <el-button type="danger" plain @click="discard">弃用</el-button>
        <span v-if="!draft.gate_result.passed" style="color:#f56c6c">门禁 Error 未修复，不可采纳</span>
      </template>
      <template v-else>
        <el-button type="primary" @click="saveEdit">保存为新版（过门禁+审稿）</el-button>
        <el-button @click="editing = false">取消</el-button>
      </template>
    </div>
    <p v-if="draft.adopted_commit_hash" style="color:#67c23a">commit {{ draft.adopted_commit_hash.slice(0, 8) }}</p>
  </el-card>
</template>

<script setup>
import { ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
const props = defineProps({ draftId: Number, refreshKey: Number })
const emit = defineEmits(['changed'])
const draft = ref(null), selectedId = ref(null), editing = ref(false)
const form = ref({}), yamlText = ref('')

async function load(id) {
  draft.value = await api.draft(id || props.draftId)
  selectedId.value = draft.value.id
  editing.value = false
}
watch(() => [props.draftId, props.refreshKey], () => load(), { immediate: true })

function startEdit() {
  const p = draft.value.payload
  form.value = {
    title: p.title, content: p.content || '', source_ref: p.source_ref || '',
    preconditions: (p.preconditions || []).join('\n'),
    steps: (p.steps || []).join('\n'),
    verification_points: (p.verification_points || []).map(v => v.expect).join('\n'),
  }
  yamlText.value = draft.value.payload_text
  editing.value = true
}
async function saveEdit() {
  try {
    let body
    if (draft.value.kind === 'knowledge') {
      body = { payload: { ...draft.value.payload, title: form.value.title,
        content: form.value.content, source_ref: form.value.source_ref } }
    } else if (draft.value.kind === 'functional_case') {
      const lines = s => s.split('\n').map(x => x.trim()).filter(Boolean)
      body = { payload: { ...draft.value.payload, title: form.value.title,
        preconditions: lines(form.value.preconditions), steps: lines(form.value.steps),
        verification_points: lines(form.value.verification_points).map(expect => ({ expect })) } }
    } else body = { yaml_text: yamlText.value }
    const nd = await api.editDraft(draft.value.id, body)
    ElMessage.success(`已保存为 v${nd.version}`)
    emit('changed')
  } catch (e) { ElMessage.error(e.response?.data?.detail || e.message) }
}
async function adopt() {
  try {
    if (draft.value.gate_result.warnings?.length) {
      await ElMessageBox.confirm('草案有 Warning（' +
        draft.value.gate_result.warnings.map(w => w.message).join('；') + '），确认采纳？', 'Warning 确认')
    }
    const r = await api.adoptDraft(draft.value.id, true)
    ElMessage.success(`已采纳 ${r.file_path}，commit ${r.commit_hash.slice(0, 8)}`)
    emit('changed')
  } catch (e) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.message || e.response?.data?.detail || e.message)
  }
}
async function discard() {
  await api.discardDraft(draft.value.id)
  ElMessage.success('已弃用')
  emit('changed')
}
</script>

<style scoped>
.mono { font-family: monospace; font-size: 12px; white-space: pre-wrap; word-break: break-all; }
</style>
